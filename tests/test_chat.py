import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aquasolar.chat import ChatService, valid_id, context_messages

class ChatTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.sid='a'*32;self.jid='b'*32
        self.session={'id':self.sid,'title':'test','turns':[],'messages':[],'artifacts':[]}

    def service(self,model):
        c=ChatService(self.root,model)
        c.jobs[self.jid]={'status':'running','events':[],'cancel':False,'answer':''}
        return c

    def test_tool_loop_and_follow_up_memory(self):
        seen=[]
        def model(messages):
            seen.append(list(messages))
            if messages[-1]['role']=='user' and len(seen)==1:
                return {'role':'assistant','content':'','tool_calls':[{'function':{'name':'list_assessments','arguments':{}}}]}
            return {'role':'assistant','content':'No saved assessments.'}
        c=self.service(model);c.run(self.jid,self.session,'Show my assessments')
        self.assertEqual(c.jobs[self.jid]['status'],'complete')
        self.assertEqual(seen[1][-1]['role'],'tool')
        c.run(self.jid,c.session(self.sid),'What did you find?')
        self.assertTrue(any(m.get('content')=='Show my assessments' for m in seen[-1]))
        self.assertNotIn('turns',c.public_session(self.sid))

    def test_unregistered_tool_cannot_execute(self):
        c=self.service(lambda _: {})
        with self.assertRaises(ValueError):c.execute('shell',{'command':'anything'},lambda *a:None,lambda:None,self.session)

    def test_path_traversal_rejected(self):
        for bad in ['../result','a'*31,'A'*32,None]:
            with self.assertRaises(ValueError):valid_id(bad)

    def test_context_drops_whole_old_turns(self):
        old=[{'role':'user','content':'旧'*3000},{'role':'assistant','content':'old answer'}]
        recent=[{'role':'user','content':'recent'},{'role':'assistant','content':'recent answer'}]
        current=[{'role':'user','content':'follow up'}]
        messages=context_messages([old,recent],current)
        self.assertNotIn(old[0],messages);self.assertNotIn(old[1],messages)
        self.assertIn(recent[0],messages);self.assertEqual(messages[-1],current[0])

    def test_model_failure_not_saved_as_answer(self):
        def broken(_):raise RuntimeError('Model unavailable')
        c=self.service(broken);c.run(self.jid,self.session,'hello')
        self.assertEqual(c.jobs[self.jid]['status'],'failed')
        self.assertEqual(c.sessions(),[])

    def test_structured_response_is_visible_answer(self):
        c=self.service(lambda _: {'role':'assistant','content':'','tool_calls':[{'function':{'name':'respond_to_user','arguments':'{"message":"Hello from AquaSolar"}'}}]})
        c.run(self.jid,self.session,'hello')
        self.assertEqual(c.jobs[self.jid]['answer'],'Hello from AquaSolar')
        self.assertNotIn('tool_calls',c.session(self.sid)['turns'][-1][-1])

    def test_cancel_prevents_tool_execution(self):
        calls=[]
        c=self.service(lambda m:calls.append(m));c.jobs[self.jid]['cancel']=True
        c.run(self.jid,self.session,'hello')
        self.assertEqual(c.jobs[self.jid]['status'],'cancelled');self.assertFalse(calls)

    def test_missing_model_does_not_launch_fake_chat(self):
        c=self.service(lambda _: {})
        c.jobs.clear()
        with patch('aquasolar.chat.model_status',return_value={'ready':False}):
            with self.assertRaises(ValueError):c.start({'message':'hello'})

    def test_tool_errors_reach_model_with_no_fake_data(self):
        seen=[]
        def model(messages):
            seen.append(list(messages))
            if len(seen)==1:return {'role':'assistant','content':'','tool_calls':[{'function':{'name':'get_assessment','arguments':{'run_id':'../bad'}}}]}
            return {'role':'assistant','content':'The requested report could not be read.'}
        c=self.service(model);c.run(self.jid,self.session,'read report')
        self.assertIn('Invalid identifier',seen[1][-1]['content'])
        self.assertEqual(c.jobs[self.jid]['status'],'complete')

if __name__=='__main__':unittest.main()


class ReasoningLeakTests(unittest.TestCase):
    def test_reasoning_without_opening_tag_is_removed(self):
        from aquasolar.chat import public_text
        self.assertEqual(public_text('Okay, let me think step by step.\n</think>\n\nThe best candidate is A.'), 'The best candidate is A.')
        self.assertEqual(public_text('<think>plan</think>Answer'), 'Answer')
        self.assertEqual(public_text('<think>unfinished reasoning'), '')
        self.assertEqual(public_text('Plain answer'), 'Plain answer')
        self.assertEqual(public_text(None), '')


class ArchiveTests(unittest.TestCase):
    def test_archive_moves_conversation_out_of_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = ChatService(Path(tmp), lambda _: {})
            sid = 'c' * 32
            (Path(tmp) / 'chats').mkdir()
            (Path(tmp) / 'chats' / (sid + '.json')).write_text('{"id":"%s","title":"t","turns":[],"messages":[],"artifacts":[]}' % sid, encoding='utf-8')
            self.assertEqual(len(c.sessions()), 1)
            c.archive(sid)
            self.assertEqual(c.sessions(), [])
            self.assertTrue((Path(tmp) / 'chats-archive' / (sid + '.json')).exists())
            with self.assertRaises(ValueError):
                c.archive('../x')
