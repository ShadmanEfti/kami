from pydantic import BaseModel

class Health(BaseModel):
    status:str
    model:str
    ollama:bool

    