from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import patch
from hashlib import sha256
from ledger import Memory, analyse, scan


class LedgerRules(TestCase):
    def setUp(self):
        self.store=Memory()

    def test_24_submissions(self):
        def read(i):
            return analyse(self.store,str(i)+".txt",b"Hill climb.")
        with patch("ledger.scan",wraps=scan) as f, ThreadPoolExecutor(8) as pool:
            data=list(pool.map(read,range(24)))
        self.assertEqual(f.call_count,1)
        self.assertEqual(sum(x[1] for x in data),23)
        self.assertTrue(all(x[2]==data[0][2] for x in data))

    def test_raw_identity(self):
        a,b=[analyse(self.store,"Race.txt",x) for x in (b"Wet.",b"Wet.\n")]
        self.assertNotEqual(a[0],b[0])
        self.assertEqual(a[2],b[2])

    def test_expired_and_stale(self):
        key=sha256(b"Rain").hexdigest()
        self.store.put(key,None,dict(Status="busy",Until=0))
        old,_=self.store.fetch(key)
        self.assertFalse(analyse(self.store,"race.txt",b"Rain")[1])
        self.assertFalse(self.store.put(key,old,dict(Status="retry")))
        self.assertTrue(analyse(self.store,"other.txt",b"Rain")[1])

    def test_failure_is_recoverable(self):
        with patch("ledger.scan",side_effect=RuntimeError()):
            with self.assertRaises(RuntimeError):
                analyse(self.store,"a",b"Rain")
        self.assertEqual([],self.store.ready())
        self.assertFalse(analyse(self.store,"a",b"Rain")[1])

    def test_busy_reservation(self):
        key=sha256(b"Hill").hexdigest()
        self.store.put(key,None,dict(Status="busy",Until=10**11))
        with self.assertRaises(TimeoutError):
            analyse(self.store,"a",b"Hill",wait=.03)
