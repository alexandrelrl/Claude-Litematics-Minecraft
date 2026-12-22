"""litebuild : construire, voir, controler et ecrire des .litematic. Python 3.9+, sans dependance."""
from . import audit, blocks, geometry, kit, render, voxel
from .blocks import AIR, BlockError, nearest, ramp, state, suggest, variant
from .canvas import Build
from .geometry import Sdf, box, capsule, ellipsoid, gradient, layers, mix, noise, rand, sphere, spline, torus, union
from .voxel import load_image, load_mesh, pixel_art, voxelize
from . import world

__version__ = "1.1.0"
