"""Generate the tray icon from vector primitives during packaging."""
from PIL import Image, ImageDraw
from pathlib import Path
art=Image.new('RGBA',(256,256))
d=ImageDraw.Draw(art)
d.rounded_rectangle((0,0,255,255),radius=64,fill='#126844')
d.polygon([(40,151),(216,151),(180,203),(76,203)],fill='white')
d.polygon([(117,40),(117,132),(50,132)],fill='#94f0bc')
d.polygon([(134,55),(134,132),(203,132)],fill='white')
art.save(Path(__file__).with_name('ark.ico'),sizes=[(n,n) for n in (16,20,24,32,40,48,64,128,256)])
