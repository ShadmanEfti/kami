from db import get_connection
from errors import InvalidRequest

# In memories and memory_candidates, conversation_id is SCOPE:
#   NULL    -> global, visible from every conversation
#   an id   -> visible only inside that conversation
#
# Users refer to rows by scoped number, never by id:
#   global       -> "g1", "g2", ...
#   conversation -> "1", "2", ...   (per conversation)
# Numbers are never reused: rows are soft-deleted, so MAX(number) only grows.

VALID_SCOPES=("global","conversation")

def _scope_clause(conversation_id):
    if conversation_id is None:
        return "conversation_id IS NULL",()
    return "conversation_id=?",(conversation_id,)

def _next_number(conn,table,conversation_id):
    where,params=_scope_clause(conversation_id)
    return conn.execute(
        f"SELECT COALESCE(MAX(number),0)+1 FROM {table} WHERE {where}",params
    ).fetchone()[0]

def label(conversation_id,number):
    return f"g{number}" if conversation_id is None else str(number)

def parse_ref(ref,conversation_id):
    ref=ref.strip().lower()
    if ref.startswith("g") and ref[1:].isdigit():
        return None,int(ref[1:])
    if ref.isdigit():
        if conversation_id is None:
            raise InvalidRequest("Not in a conversation; use a global number like g1")
        return conversation_id,int(ref)
    raise InvalidRequest(f"Not a valid number: {ref!r}")

def add_memory(content,conversation_id=None,source="manual"):
    content= content.strip()
    if not content:
        raise InvalidRequest("Memory content cannot be empty")

    conn=get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        number=_next_number(conn,"memories",conversation_id)
        conn.execute(
            "INSERT INTO memories (conversation_id,number,content,source) VALUES(?,?,?,?)",
            (conversation_id,number,content,source),
        )
        conn.commit()
        return label(conversation_id,number)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def list_memories(conversation_id=None,include_inactive=False):
    clauses,params=[],[]
    if not include_inactive:
        clauses.append("is_active=1")
    if conversation_id is None:
        clauses.append("conversation_id IS NULL")
    else:
        clauses.append("(conversation_id IS NULL OR conversation_id=?)")
        params.append(conversation_id)

    sql=(
        "SELECT conversation_id,number,content,source,is_active,created_at "
        "FROM memories WHERE "+" AND ".join(clauses)+
        " ORDER BY conversation_id IS NOT NULL,number"
    )
    conn=get_connection()
    try:
        return [
            {
                "ref":label(r["conversation_id"],r["number"]),
                "scope":"global" if r["conversation_id"] is None else "conversation",
                "content":r["content"],
                "source":r["source"],
                "is_active":bool(r["is_active"]),
                "created_at":r["created_at"],
            }
            for r in conn.execute(sql,params).fetchall()
        ]
    finally:
        conn.close()

def deactivate_memory(ref,conversation_id=None):
    scope_id,number=parse_ref(ref,conversation_id)
    where,params=_scope_clause(scope_id)
    conn=get_connection()
    try:
        cursor=conn.execute(
            f"UPDATE memories SET is_active=0 WHERE {where} AND number=? AND is_active=1",
            (*params,number),
        )
        conn.commit()
        return cursor.rowcount>0
    finally:
        conn.close()

def get_active_memories(conversation_id=None):
    conn=get_connection()
    try:
        rows=conn.execute(
            """
            SELECT id,conversation_id,number,content FROM memories
            WHERE is_active=1 AND (conversation_id IS NULL OR conversation_id=?)
            ORDER BY conversation_id IS NOT NULL,number
            """,
            (conversation_id,),
        ).fetchall()
        return [
            {"id":r["id"],"ref":label(r["conversation_id"],r["number"]),"content":r["content"]}
            for r in rows
        ]
    finally:
        conn.close()

def add_candidate(content,conversation_id=None):
    content=content.strip()
    if not content:
        raise InvalidRequest("Candidate content cannot be empty")

    conn=get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        number=_next_number(conn,"memory_candidates",conversation_id)
        conn.execute(
            "INSERT INTO memory_candidates(conversation_id,number,content) VALUES (?,?,?)",
            (conversation_id,number,content),
        )
        conn.commit()
        return label(conversation_id,number)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def list_pending(conversation_id=None):
    conn=get_connection()
    try:
        rows=conn.execute(
            """
            SELECT conversation_id,number,content FROM memory_candidates
            WHERE status='pending' AND (conversation_id IS NULL OR conversation_id=?)
            ORDER BY conversation_id IS NOT NULL,number
            """,
            (conversation_id,),
        ).fetchall()
        return [
            {
                "ref":label(r["conversation_id"],r["number"]),
                "scope":"global" if r["conversation_id"] is None else "conversation",
                "content":r["content"],
            }
            for r in rows
        ]
    finally:
        conn.close()

def accept_candidate(ref,conversation_id=None,scope="global"):
    if scope not in VALID_SCOPES:
        raise InvalidRequest(f"Unknown scope {scope!r}; expected 'global' or 'conversation'")
    if scope=="conversation" and conversation_id is None:
        raise InvalidRequest("Not in a conversation, so there is nothing to scope to")

    cand_scope,cand_number=parse_ref(ref,conversation_id)
    where,params=_scope_clause(cand_scope)
    memory_scope=conversation_id if scope=="conversation" else None

    conn=get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute(
            f"SELECT id,content FROM memory_candidates "
            f"WHERE {where} AND number=? AND status='pending'",
            (*params,cand_number),
        ).fetchone()
        if row is None:
            conn.rollback()
            return None

        number=_next_number(conn,"memories",memory_scope)
        cursor=conn.execute(
            "INSERT INTO memories (conversation_id,number,content,source) "
            "VALUES (?,?,?,'extracted')",
            (memory_scope,number,row["content"]),
        )
        conn.execute(
            "UPDATE memory_candidates SET status='accepted',memory_id=?,"
            "decided_at=datetime('now') WHERE id=?",
            (cursor.lastrowid,row["id"]),
        )
        conn.commit()
        return label(memory_scope,number)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def reject_candidate(ref,conversation_id=None):
    scope_id,number=parse_ref(ref,conversation_id)
    where,params=_scope_clause(scope_id)
    conn=get_connection()
    try:
        cursor=conn.execute(
            f"UPDATE memory_candidates SET status='rejected',decided_at=datetime('now') "
            f"WHERE {where} AND number=? AND status='pending'",
            (*params,number),
        )
        conn.commit()
        return cursor.rowcount>0
    finally:
        conn.close()

def list_rejected():
    conn=get_connection()
    try:
        rows=conn.execute(
            "SELECT content FROM memory_candidates WHERE status='rejected'"
        ).fetchall()
        return [r["content"] for r in rows]
    finally:
        conn.close()

