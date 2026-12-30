from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4
from fastapi import HTTPException, Response
from backend.app.services import call_status as status
from backend.app.services.calling_agent import call_event
from backend.app.api.v1.endpoints.communication import voice_summary


class StatusTests(unittest.IsolatedAsyncioTestCase):
    def test_privacy(self):
        row = dict(status='closed', description='road damage', is_sensitive=False,
                   identity_hidden=False, sensitive=False, identity_hiding=False)
        for lang, phrases in status.PHRASES.items():
            self.assertEqual(status.phrase(SimpleNamespace(**row), lang), phrases[5])
            for key in ('is_sensitive','identity_hidden','sensitive','identity_hiding'):
                self.assertEqual(status.phrase(SimpleNamespace(**{**row,key:True}),lang),phrases[0])
            self.assertEqual(status.phrase(None,lang),phrases[0])
            self.assertEqual(status.phrase(SimpleNamespace(**{**row,'status':'unknown'}),lang),phrases[0])

    async def test_revoked(self):
        db=AsyncMock()
        db.get.return_value=SimpleNamespace(is_active=True,is_service_account=False,phone_number='p')
        with patch.object(status,'bound',AsyncMock(return_value=False)):
            self.assertIsNone(await status.latest(db,uuid4(),'p','en'))
        db.execute.assert_not_awaited()

    async def test_ownership(self):
        db=AsyncMock()
        db.get.return_value=SimpleNamespace(is_active=True,is_service_account=False,phone_number='p')
        db.execute.return_value=Mock()
        db.execute.return_value.first.return_value=None
        uid=uuid4()
        with patch.object(status,'bound',AsyncMock(return_value=True)):
            await status.latest(db,uid,'p','en')
        query=db.execute.await_args.args[0].compile()
        self.assertIn(uid,query.params.values())
        self.assertIn('citizens.user_id',str(query))

    async def test_summary(self):
        actor=Mock(user_id=uuid4())
        actor.allows.return_value=False
        db=AsyncMock()
        with self.assertRaises(HTTPException) as denied:
            await voice_summary(Response(),actor,db)
        self.assertEqual(denied.exception.status_code,403)
        db.execute.assert_not_awaited()
        actor.allows.return_value=True
        event=call_event(uuid4(),'started')
        db.execute.return_value=[(event.action,3)]
        self.assertEqual((await voice_summary(Response(),actor,db))['started'],3)
