"""Typed simulation commands; message text never selects arbitrary tools."""
from typing import Annotated,Literal
from uuid import UUID
from pydantic import Field
from backend.app.schemas.citizen import Strict,DraftCreate,Confirm

class DraftCommand(Strict):
    action:Literal['create_draft']
    draft:DraftCreate
class ConfirmCommand(Strict):
    action:Literal['confirm_draft']
    draft_id:UUID
    confirmation:Confirm
class TrackCommand(Strict):
    action:Literal['track']
    reference:str=Field(min_length=1,max_length=100)
class ClarifyCommand(Strict):
    action:Literal['clarify']
    reference:str=Field(min_length=1,max_length=100)
    version:int=Field(ge=1)
    text:str=Field(min_length=1,max_length=4000)

Command=Annotated[DraftCommand|ConfirmCommand|TrackCommand|ClarifyCommand,Field(discriminator='action')]
class SimulatedMessage(Strict):
    event_id:UUID
    channel:Literal['email','whatsapp','sms']
    command:Command
