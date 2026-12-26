"""Shared authoring and VRM metadata. Units are millimetres, x/front/height."""
CHAINS = dict(Curl=[(0, 63, 1542), (-12, 56, 1577), (0, 45, 1601), (21, 39, 1607)])
for sign, side in [(-1, 'R'), (1, 'L')]:
    CHAINS['Temple_'+side]=[(sign*77, 55, 1422), (sign*72, 48, 1367),
                           (sign*69, 45, 1324), (sign*50, 51, 1293)]
    CHAINS['Sash_'+side]=[(sign*101,-70,1400), (sign*109,-71,1366),
                         (sign*124,-84,1327), (sign*134,-95,1294)]


def toon(name):
    skin = name in ('Porcelain','Skin','Rose','Nape','Neck')
    hair = name in ('Under','Fringe','Starlight','Silk','Braid','Crown')
    flat = name in ('Obsidian','White','Catchlight','Mouth','Liner','Lashes','Brows')
    config = dict(shadeColorFactor=[.98,.98,1] if flat else [.97,.81,.78] if skin
                  else [.49,.57,.78] if hair else [.62,.65,.79],
                  shadingShiftFactor=.16 if skin else .06,
                  shadingToonyFactor=.62 if skin else .73)
    if hair or name in ('Winter','Ivory','Collar','Rib','Tie','TieWinter'):
        config.update(parametricRimColorFactor=[.096,.168,.31] if hair else [.04,.062,.122],
                      parametricRimFresnelPowerFactor=3.1, rimLightingMixFactor=.35)
    if name == 'Porcelain':
        config.update(outlineWidthMode='worldCoordinates', outlineWidthFactor=.00039,
                      outlineColorFactor=[.225,.093,.097])
    return config
