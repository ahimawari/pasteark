import unittest
from core import *

class Test(unittest.TestCase):
    def test_cases(self):
        for i,line in enumerate((ROOT/'cases.txt').read_text(encoding='utf8').splitlines()):
            x,y=line.split('\t')
            with self.subTest(row=i+1):
                self.assertEqual(redact(x),y)

    def test_binding(self):
        self.assertEqual(pair(DEFAULT),DEFAULT)
        for key in ('Ctrl+C','Ctrl+V','Ctrl+Ctrl+C','Alt+Shift+Tab','Shift+Ctrl+C'):
            with self.assertRaises(ValueError):
                pair([DEFAULT[0],key])

    def test_stale_or_unknown(self):
        calls=[]
        for s in ('', '普通内容','a'*32769,'验证码：123456','a\0b'):
            for mode in (True,False):
                with self.assertRaises(ValueError):
                    deliver(mode,s,lambda:False,calls.append,calls.append)
        self.assertEqual(calls,[])

    def test_destination(self):
        a,b=[],[]
        for mode in (True,False):
            deliver(mode,'验证码：123456',lambda:True,a.append,b.append)
        self.assertEqual(a,b)
        self.assertEqual(a,['验证码：[验证码1]'])

    def test_layout(self):
        self.assertEqual(redact('a@b.co\r\n\t13812345678'),'[邮箱1]\r\n\t[手机1]')
        self.assertEqual(redact('验证码：123456，验证码：123456'),'验证码：[验证码1]，验证码：[验证码1]')
        with self.assertRaises(ValueError):
            prepare('普通内容')

