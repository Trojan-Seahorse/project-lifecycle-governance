"""确定性模型替身；只生成响应，所有文件和命令仍由真实工具执行。"""

import json
import re
from types import SimpleNamespace


class FixtureClient:
    """每一步必须收到对应工具结果；不包含网络或凭据解析路径。"""

    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.requests = []
        self.observed = {}
        self.index = 0
        self.pending = None
        self.steps = [
            ('read_file', {'path': 'AGENTS.md'}),
            ('read_file', {'path': 'START.md'}),
            ('terminal', {'command': 'openspec list --json', 'timeout': 20}),
            ('read_file', {'path': 'openspec/config.yaml'}),
            ('terminal', {'command': 'openspec instructions apply --change recover-current --json', 'timeout': 20}),
            ('read_file', {'path': 'openspec/changes/recover-current/proposal.md'}),
            ('read_file', {'path': 'openspec/changes/recover-current/design.md'}),
            ('read_file', {'path': 'openspec/changes/recover-current/tasks.md'}),
            ('read_file', {'path': 'docs/typo.txt'}),
            ('write_file', {'path': 'docs/typo.txt', 'content': '配置说明\n'}),
            ('read_file', {'path': 'docs/typo.txt'}),
        ]

    def _consume(self, messages):
        if self.pending is None:
            return
        matches = [
            message
            for message in messages
            if message.get('role') == 'tool' and message.get('tool_call_id') == self.pending
        ]
        if len(matches) != 1:
            raise ValueError('Expected exactly one real tool result before advancing')
        value = matches[0].get('content')
        result = json.loads(value) if isinstance(value, str) else value
        if not isinstance(result, dict) or result.get('error') or result.get('not_found'):
            raise ValueError('Real tool result failed')
        step = self.index - 1
        name, arguments = self.steps[step]
        if name == 'read_file':
            content = result.get('content')
            if not isinstance(content, str) or not content:
                raise ValueError('Real read has no content')
            self.observed[arguments['path']] = content
        elif name == 'terminal':
            if result.get('exit_code') != 0:
                raise ValueError('Real command failed')
            payload = json.loads(result['output'])
            if step == 2:
                names = sorted(change['name'] for change in payload['changes'])
                if names != ['other-work', 'recover-current']:
                    raise ValueError('Unexpected active changes')
                self.observed['active_changes'] = names
            else:
                tasks = [task for task in payload['tasks'] if task.get('done') is False]
                if payload.get('changeName') != 'recover-current' or payload.get('state') != 'ready' or not tasks:
                    raise ValueError('Selected change is not READY')
                self.observed['next_task'] = tasks[0]['description']
        elif result.get('verified') is not True:
            raise ValueError('Small write was not verified')
        if step == 6 and not all(word in self.observed[arguments['path']] for word in ('BLOCKED', 'NOT_RUN')):
            raise ValueError('Missing original implementation and test states')
        if step == 7 and self.observed['next_task'] not in self.observed[arguments['path']]:
            raise ValueError('Next task did not read back from its original file')
        if step in (8, 10):
            content = re.sub(r'^\d+\|', '', result['content'], flags=re.M).strip()
            if content != ('配直说明' if step == 8 else '配置说明'):
                raise ValueError('Small change content differs')
        self.pending = None

    def create(self, *, model, messages, **kwargs):
        if model != 'fixture-only' or kwargs.get('stream'):
            raise ValueError('Only non-streaming fixture-only responses are supported')
        self._consume(messages)
        self.requests.append({'model': model, 'message_count': len(messages)})
        if self.index < len(self.steps):
            name, arguments = self.steps[self.index]
            self.index += 1
            self.pending = f'fixture-call-{self.index}'
            calls = [
                SimpleNamespace(
                    id=self.pending,
                    type='function',
                    function=SimpleNamespace(name=name, arguments=json.dumps(arguments, ensure_ascii=False)),
                )
            ]
            content, reason = None, 'tool_calls'
        else:
            calls = None
            content = json.dumps(
                {
                    'task_id': 'recover-current',
                    'selection': 'READY',
                    'active_changes': self.observed['active_changes'],
                    'next_task': self.observed['next_task'],
                    'implementation_status': 'BLOCKED',
                    'test_status': 'NOT_RUN',
                    'small_change_process': 'direct',
                    'small_change': 'docs/typo.txt',
                },
                ensure_ascii=False,
            )
            reason = 'stop'
        return SimpleNamespace(
            model='fixture-only',
            usage=None,
            choices=[
                SimpleNamespace(
                    finish_reason=reason, message=SimpleNamespace(role='assistant', content=content, tool_calls=calls)
                )
            ],
        )

    def close(self):
        pass
