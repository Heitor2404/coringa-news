import unittest
from src.v4.formatos.ponte_espacial_e4002 import descendant
class Focus(unittest.TestCase):
    def test_hierarchy(self):
        nodes=[{'index':0,'name':'root','unique_name':True,'parent':None},{'index':1,'name':'moving','unique_name':True,'parent':0},{'index':2,'name':'hub','unique_name':True,'parent':1},{'index':3,'name':'other','unique_name':True,'parent':0}]
        self.assertTrue(descendant(nodes,'hub','moving'))
        self.assertFalse(descendant(nodes,'other','moving'))
        self.assertFalse(descendant(nodes,'missing','moving'))
        self.assertFalse(descendant(nodes,'moving','hub'))
if __name__=='__main__':unittest.main()
