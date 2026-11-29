import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from core import body_hash
from cloud_worker import CloudWorker
import test_cloud_worker
from test_cloud_worker import MemoryStore
from test_publisher import FakeBuffer

SUBSCRIBE = 'https://youtube.com/@molinaInvest?sub_confirmation=1'
CATALOG = Path(__file__).resolve().parents[1] / 'youtube-editions.json'

class YouTubeEditionsTests(unittest.TestCase):
    now = datetime(2026, 11, 21, 9, tzinfo=timezone.utc)

    def setup_root(self, tmp):
        root = Path(tmp)
        test_cloud_worker.CloudWorkerTests().setup_root(root)
        return root

    def put_editions(self, root, count=1):
        editions = json.loads(CATALOG.read_text(encoding='utf-8'))[:count]
        (root / CATALOG.name).write_text(json.dumps(editions), encoding='utf-8')
        return editions

    def test_cloud_uses_one_existing_slot_and_preserves_idempotent_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.setup_root(tmp)
            editions = self.put_editions(root)
            store = MemoryStore()
            client = FakeBuffer()
            original = client.create_post
            def check(channel, text, due, image):
                if SUBSCRIBE in text:
                    row = next(r for r in store.value['journal'] if r['id'] == 'initial-2')
                    self.assertEqual(row['status'], 'inflight')
                    self.assertEqual(row['body_hash'], body_hash(text))
                    self.assertIn(editions[0]['edition_id'], store.value['youtube_editions_used'])
                return original(channel, text, due, image)
            client.create_post = check
            worker = CloudWorker(root, store, client, preflight=lambda url: None)
            result = worker.run(self.now)
            self.assertEqual(result['scheduled'], 3)
            self.assertEqual(result['youtube_posts_scheduled'], 1)
            self.assertEqual(result['youtube_inventory_remaining'], 0)
            self.assertEqual([SUBSCRIBE in text for text in client.created], [False, False, True])
            self.assertEqual(worker.run(self.now + timedelta(minutes=1))['scheduled'], 0)
            self.assertEqual(len(client.created), 3)
            self.assertEqual(store.value['calls'], {})

    def test_existing_evening_post_is_never_modified_and_does_not_consume_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.setup_root(tmp)
            store = MemoryStore()
            client = FakeBuffer()
            worker = CloudWorker(root, store, client, preflight=lambda url: None)
            worker.run(self.now)
            before = copy.deepcopy(store.value)
            self.put_editions(root)
            result = worker.run(self.now)
            self.assertEqual(result['scheduled'], 0)
            self.assertEqual(result['youtube_inventory_remaining'], 1)
            self.assertEqual(store.value['catalog'], before['catalog'])
            self.assertEqual(store.value['journal'], before['journal'])

    def test_source_and_subscribe_are_both_required(self):
        from youtube_editions import load_editions
        with tempfile.TemporaryDirectory() as tmp:
            root = self.setup_root(tmp)
            editions = self.put_editions(root)
            editions[0]['body'] = editions[0]['body'].replace(SUBSCRIBE, 'https://youtube.com/@other')
            path = root / CATALOG.name
            path.write_text(json.dumps(editions))
            with self.assertRaisesRegex(ValueError, 'inscrição'):
                load_editions(path)
