"""Independent disposable-state Docker acceptance and transport checks."""
import http.client
import json
import unittest
import urllib.parse
from unittest.mock import patch

import resource_docker_actions as actions
import test_resource_docker_actions as fixtures
import test_resource_docker_http as http_fixtures

ID = fixtures.ID


class IndependentPersistence(unittest.TestCase):
    setUp = fixtures.Actions.setUp
    tearDown = fixtures.Actions.tearDown
    plan = fixtures.Actions.plan
    execute = fixtures.Actions.execute

    def reload(self):
        return actions.DockerService(self.s.state_dir, runner=self.fake,
            clock=lambda: self.now, environ={}, which=lambda _: '/docker')

    def test_durable_intent_precedes_effect_and_reload_replays_same_operation(self):
        original = self.s.runner
        witnessed = []
        def runner(argv, *args):
            if 'start' in argv:
                persisted = json.loads((self.s.state_dir / 'journal.json').read_text())
                operation = next(iter(persisted['operations'].values()))
                self.assertEqual(operation['targets'][0]['steps'][0]['intent_at'], self.now)
                self.assertEqual(operation['targets'][0]['steps'][0]['outcome'], 'pending')
                self.assertEqual(persisted['plans'][operation['plan_id']]['_operation_id'], operation['operation_id'])
                witnessed.append(operation['operation_id'])
            return original(argv, *args)
        self.s.runner = runner
        plan = self.plan()
        status, operation = self.execute(plan)
        self.assertEqual(status, 202)
        self.s.wait()
        self.assertEqual(witnessed, [operation['operation_id']])
        reloaded = self.reload()
        before = len(self.fake.calls)
        status, replay = reloaded.dispatch('POST', '/api/docker/execute',
            body={k: plan[k] for k in ('plan_id', 'nonce', 'confirmation')})
        self.assertEqual(status, 202)
        self.assertEqual(replay['operation_id'], operation['operation_id'])
        self.assertEqual(replay['state'], 'completed')
        self.assertEqual(len(self.fake.calls), before)

    def test_intent_fsync_failure_never_effects_or_repeats_after_reload(self):
        plan = self.plan()
        original = self.s._persist
        def persist():
            if any(step['intent_at'] is not None for operation in self.s.operations.values()
                   for target in operation['targets'] for step in target['steps']):
                with patch.object(actions.os, 'fsync', side_effect=OSError('intent fsync failed')):
                    original()
            else:
                original()
        self.s._persist = persist
        _, operation = self.execute(plan)
        self.s.wait()
        self.assertFalse(any('start' in call for call in self.fake.calls))
        reloaded = self.reload()
        before = len(self.fake.calls)
        _, replay = reloaded.dispatch('POST', '/api/docker/execute',
            body={k: plan[k] for k in ('plan_id', 'nonce', 'confirmation')})
        self.assertEqual(replay['operation_id'], operation['operation_id'])
        self.assertEqual(replay['state'], 'unknown')
        self.assertEqual(len(self.fake.calls), before)

    def test_changed_context_alias_blocks_reviewed_effect(self):
        original = self.s.runner
        context = ['reviewed-context']
        def runner(argv, *args):
            if 'context' in argv and 'show' in argv:
                return context[0]
            return original(argv, *args)
        self.s.runner = runner
        plan = self.plan()
        context[0] = 'replacement-context'
        self.execute(plan)
        self.s.wait()
        self.assertFalse(any('start' in call for call in self.fake.calls),
                         'A changed context alias reached the mutation runner')

    def test_endpoint_change_after_durable_intent_blocks_effect(self):
        original_runner = self.s.runner
        endpoint = ['unix:///tmp/reviewed.sock']
        def runner(argv, *args):
            if 'context' in argv and 'inspect' in argv:
                return json.dumps(endpoint[0])
            return original_runner(argv, *args)
        self.s.runner = runner
        plan = self.plan()
        original_persist = self.s._persist
        def persist():
            original_persist()
            if any(step['intent_at'] is not None for operation in self.s.operations.values()
                   for target in operation['targets'] for step in target['steps']):
                endpoint[0] = 'unix:///tmp/replacement.sock'
        self.s._persist = persist
        self.execute(plan)
        self.s.wait()
        self.assertFalse(any('start' in call for call in self.fake.calls))

    def test_context_change_after_effect_fails_verification_and_reload_never_replays(self):
        original = self.s.runner
        context = ['reviewed-context']
        def runner(argv, *args):
            if 'context' in argv and 'show' in argv:
                return context[0]
            result = original(argv, *args)
            if 'start' in argv:
                context[0] = 'replacement-context'
            return result
        self.s.runner = runner
        plan = self.plan()
        _, operation = self.execute(plan)
        self.s.wait()
        result = self.s.operations[operation['operation_id']]
        self.assertEqual(result['state'], 'failed')
        self.assertTrue(result['reinspection_required'])
        self.assertEqual(sum('start' in call for call in self.fake.calls), 1)
        reloaded = self.reload()
        _, replay = reloaded.dispatch('POST', '/api/docker/execute',
            body={k: plan[k] for k in ('plan_id', 'nonce', 'confirmation')})
        self.assertEqual(replay['operation_id'], operation['operation_id'])
        self.assertEqual(replay['state'], 'failed')
        self.assertEqual(sum('start' in call for call in self.fake.calls), 1)

    def test_unconsumed_plan_reload_is_refused_without_effect(self):
        plan = self.plan()
        self.s._persist()
        reloaded = self.reload()
        before = len(self.fake.calls)
        status, result = reloaded.dispatch('POST', '/api/docker/execute',
            body={k: plan[k] for k in ('plan_id', 'nonce', 'confirmation')})
        self.assertEqual(status, 409)
        self.assertIs(result.get('accepted'), False)
        self.assertEqual(len(self.fake.calls), before)


class IndependentHTTP(http_fixtures.DockerHTTPTests):
    def test_raw_framing_host_auth_and_exact_fields(self):
        parsed = urllib.parse.urlsplit(self.base)
        for extra, authenticated, expected in (
            ([], False, 403),
            ([('Content-Length', '2'), ('Content-Length', '2')], True, 400),
            ([('Content-Length', '2'), ('Transfer-Encoding', '')], True, 400),
            ([('Content-Length', '2'), ('Host', 'evil.invalid')], True, 403),
        ):
            connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=1)
            connection.putrequest('POST', '/api/docker/disk', skip_host=any(k == 'Host' for k, _ in extra))
            if authenticated:
                connection.putheader('X-Recursos-Token', self.token)
            for key, value in extra:
                connection.putheader(key, value)
            connection.endheaders(b'{}')
            self.assertEqual(connection.getresponse().status, expected)
            connection.close()
        self.assertEqual(self.request('api/docker/plans',
            {'operation': 'start', 'container_id': ID, 'force': True})[0], 400)
        self.assertEqual(self.request('api/docker/detail?id=' + ID[:12])[0], 400)


if __name__ == '__main__':
    unittest.main()
