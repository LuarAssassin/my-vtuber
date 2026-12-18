# Each wrist is described in the chest frame: out, forwards, up, fist closure.
guard=(12,22,6,.96); ready=(15,33,1,.9); chamber=(15,14,-19,1)
jab=(4,49,-2,1); cross=(0,48,1,1); wind=(33,-24,-7,.23)
wing=(49,4,2,.22); high=(18,29,27,.85); low=(19,27,-24,.5)
wave=(30,15,17,0); bow=(15,10,-39,.22)
arms=[
 (1,(6,19,-4,.6),(8,19,-4,.55)),(4,(10,21,-7,.35),low),
 (8,(20,18,13,.08),bow),(12,wave,chamber),(16,(33,16,15,0),chamber),
 (20,(22,14,16,0),chamber),(23,(24,18,12,.05),chamber),(27,bow,bow),
 (30,(10,29,-9,.6),guard),(33,(6,24,3,.9),guard),(35,ready,chamber),
 (43,ready,chamber),(46,guard,wind),(48,chamber,jab),(50,chamber,jab),
 (51,guard,ready),(53,jab,chamber),(54,jab,chamber),(55,ready,guard),
 (56,chamber,ready),(58,chamber,cross),(59,guard,(24,23,-6,1)),(61,guard,low),
 (63,chamber,high),(65,chamber,high),(67,guard,high),(69,guard,guard),(72,guard,guard),
 (74,ready,wind),(76,jab,chamber),(80,jab,chamber),(82,high,ready),
 (84,(23,14,26,.55),guard),(86,low,chamber),(89,low,chamber),(92,guard,ready),
 (94,wind,(22,39,1,1)),(96,wind,(-3,29,-17,.9)),(99,wind,ready),
 (102,wind,guard),(104,wind,low),(106,low,wind),(108,(5,11,-47,.2),(13,-28,32,.13)),
 (110,(5,11,-47,.2),(13,-28,32,.13)),(112,guard,wind),(114,low,wind),
 (116,guard,ready),(119,(22,29,-13,.4),(19,32,4,.3)),(125,(22,29,-13,.4),(19,32,4,.3)),
 (128,chamber,guard),(130,wind,ready),(132,wind,guard),(134,guard,guard),
 (136,ready,guard),(137,wing,ready),(138,wing,(22,35,5,.18)),(140,wind,wing),
 (144,wing,wing),(146,ready,wind),(148,low,wind),(150,low,wind),
 (153,wing,low),(155,low,wing),(157,wing,wing),(162,wing,wing),
 (164,ready,wind),(166,guard,guard),(170,guard,guard),(173,(11,41,4,.08),chamber),
 (176,(11,40,3,.06),chamber),(180,(11,40,4,.06),chamber)]
ARMS=[(f,*a,*b) for f,a,b in arms]

