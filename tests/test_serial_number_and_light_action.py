import unittest
import drama_auto_number as N
import drama_acts as A
class Regression(unittest.TestCase):
    def test_short_removed_not_full(self):
        cfg={'withdrawn_episodes':['ep10','ep11']}
        pub={'videos':[{'episode_id':'ep21','title':'Bayu Eps 19'},{'episode_id':'short_ep21','never_reupload':True}]}
        self.assertEqual(N.withdrawn_ids(cfg,pub),{'ep10','ep11'})
        self.assertEqual(N.public_eps_number('ep25',cfg=cfg,pub=pub),23)
        self.assertEqual(N.public_eps_number('short_ep21',cfg=cfg,pub=pub),19)
        self.assertFalse(N.is_withdrawn('ep21',cfg,pub))
        self.assertTrue(N.is_withdrawn('short_ep21',cfg,pub))
        self.assertFalse(N.is_withdrawn('short_ep21_suster',cfg,pub))
        self.assertEqual(N.next_full_episode(pub,cfg),'ep22')
    def test_full_withdrawn_still_blocks(self):
        cfg={'withdrawn_episodes':[]};pub={'videos':[{'episode_id':'ep11','withdrawn':True}]}
        self.assertTrue(N.is_withdrawn('ep11',cfg,pub))
        self.assertTrue(N.is_withdrawn('short_ep11',cfg,pub))
        self.assertEqual(N.public_eps_number('ep12',cfg=cfg,pub=pub),11)
    def test_beam_no_broom(self):
        for x in ('Senter saling menyapu, mereka tersentak','Cahaya senter menyapu lorong','Bayu menyapu dengan senter','Nicol mengarahkan sorotan senter'):
            self.assertNotEqual(A.detect(x),'nyapu',x)
        self.assertEqual(A.detect('Bu Darmi menyapu lantai'),'nyapu')
        self.assertEqual(A.detect('Senter saling menyapu, kemudian Bu Darmi menyapu lantai'),'nyapu')
if __name__=='__main__':unittest.main()
