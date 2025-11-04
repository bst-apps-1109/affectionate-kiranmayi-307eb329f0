from pydantic import BaseModel,Field,field_validator

import datetime

import uuid

from typing import Any, Dict, List,Optional,Tuple

import re

class Individuals(BaseModel):
    name: Optional[str]=None
    gender: Optional[str]=None


class ReadIndividuals(BaseModel):
    name: Optional[str]=None
    gender: Optional[str]=None
    class Config:
        from_attributes = True




class PostCacheTest(BaseModel):
    value: str = Field(..., max_length=100)

    class Config:
        from_attributes = True



class PutIndividualsId(BaseModel):
    id: Optional[int]=None
    name: Optional[str]=None
    gender: Optional[str]=None

    class Config:
        from_attributes = True



class PostIndividuals(BaseModel):
    name: Optional[str]=None
    gender: Optional[str]=None

    class Config:
        from_attributes = True

