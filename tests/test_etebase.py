import os
import unittest
import uuid

from etebase import Account, Base64Url, Client, FetchOptions, User, random_bytes

SERVER_URL = os.environ.get("ETEBASE_TEST_SERVER_URL", "http://localhost:3735")
COL_TYPE = "some.coltype"
PASSWORD = "SomePassword"


def new_client():
    return Client("python_test", SERVER_URL)


def signup():
    username = "test_" + uuid.uuid4().hex[:16]
    user = User(username, username + "@example.com")
    return username, Account.signup(new_client(), user, PASSWORD)


class TestUtils(unittest.TestCase):
    def test_random_bytes(self):
        self.assertEqual(32, len(random_bytes(32)))
        self.assertNotEqual(random_bytes(32), random_bytes(32))

    def test_base64(self):
        data = b"\x00\x01Something\xff"
        self.assertEqual(data, Base64Url.from_base64(Base64Url.to_base64(data)))


class TestServer(unittest.TestCase):
    def test_is_etebase_server(self):
        self.assertTrue(Account.is_etebase_server(new_client()))


class TestAccount(unittest.TestCase):
    def test_signup_login_logout(self):
        username, etebase = signup()
        etebase.logout()

        etebase = Account.login(new_client(), username, PASSWORD)
        etebase.fetch_token()
        etebase.logout()

    def test_save_restore(self):
        _, etebase = signup()
        key = random_bytes(32)
        stored = etebase.save(key)

        restored = Account.restore(new_client(), stored, key)
        restored.fetch_token()
        restored.get_collection_manager().list(COL_TYPE)
        restored.logout()


class TestCollections(unittest.TestCase):
    def setUp(self):
        _, self.etebase = signup()
        self.col_mgr = self.etebase.get_collection_manager()

    def tearDown(self):
        self.etebase.logout()

    def test_collections(self):
        col = self.col_mgr.create(COL_TYPE, {"name": "Name"}, b"Something")
        self.assertEqual(COL_TYPE, col.collection_type)
        self.assertEqual({"name": "Name"}, col.meta)
        self.assertEqual(b"Something", col.content)

        col.meta = {"name": "Name", "bloop": "blap"}
        self.assertEqual("blap", col.meta["bloop"])
        self.col_mgr.upload(col)

        col_list = self.col_mgr.list(COL_TYPE)
        self.assertEqual([col.uid], [c.uid for c in col_list.data])
        col_list = self.col_mgr.list(COL_TYPE, FetchOptions().stoken(col_list.stoken))
        self.assertEqual(0, len(list(col_list.data)))

        col2 = self.col_mgr.fetch(col.uid)
        self.assertEqual(b"Something", col2.content)
        self.assertEqual({"name": "Name", "bloop": "blap"}, col2.meta)
        col2.content = b"Something else"
        self.col_mgr.transaction(col2)

        col3 = self.col_mgr.fetch(col.uid)
        self.assertEqual(b"Something else", col3.content)
        self.assertNotEqual(col.etag, col3.etag)

        col3.delete()
        self.col_mgr.upload(col3)
        self.assertTrue(self.col_mgr.fetch(col.uid).deleted)

    def test_items(self):
        col = self.col_mgr.create(COL_TYPE, {"name": "Name"}, b"")
        self.col_mgr.upload(col)
        it_mgr = self.col_mgr.get_item_manager(col)

        item = it_mgr.create({"type": "Bla"}, b"Something item")
        self.assertNotEqual("", item.uid)
        self.assertEqual({"type": "Bla"}, item.meta)
        self.assertEqual(b"Something item", item.content)
        it_mgr.batch([item])

        item_list = it_mgr.list()
        items = list(item_list.data)
        self.assertEqual([item.uid], [it.uid for it in items])
        self.assertEqual(b"Something item", items[0].content)
        item_list = it_mgr.list(FetchOptions().stoken(item_list.stoken))
        self.assertEqual(0, len(list(item_list.data)))

        etag = item.etag
        item.meta = {"type": "Bla", "bloop": "blap"}
        item.content = b"Something item2"
        it_mgr.transaction([item])
        self.assertNotEqual(etag, item.etag)

        fetched = it_mgr.fetch(item.uid)
        self.assertEqual(b"Something item2", fetched.content)
        self.assertEqual("blap", fetched.meta["bloop"])

        fetched.delete()
        it_mgr.batch([fetched])
        self.assertTrue(it_mgr.fetch(item.uid).deleted)


if __name__ == "__main__":
    unittest.main()
