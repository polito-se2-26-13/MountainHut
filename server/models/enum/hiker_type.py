from enum import Enum

class HikerType(str,Enum):
    NEW="New"
    TEMPORARY="Temporary"
    PRESENT="Present"