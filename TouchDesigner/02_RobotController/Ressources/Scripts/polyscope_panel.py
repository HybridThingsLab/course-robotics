# Builds PolyScope (the simulator's screen via noVNC) into TouchDesigner, in /project1:
#   polyscope_panel   Container COMP with its own webrender1 inside; passes mouse and
#                     keyboard on to the page, so PolyScope can be used in TouchDesigner
#   polyscope_window  Window COMP that shows polyscope_panel in its own window
#   polyscope_button  toggle button (a copy of button1): opens / closes that window
#
# A Web Render TOP takes no input from its viewer; it only reacts to Python calls
# (interactMouse, sendKey), so the panel forwards the input.
#
# Run in the Textport (Dialogs > Textport); running it again rebuilds everything:
#   exec(open(project.folder + '/Ressources/Scripts/polyscope_panel.py').read())

PARENT = op('/project1')
URL = 'http://localhost:6080/vnc.html?autoconnect=true&resize=scale'
SIZE = (1280, 720)

# keep the settings of an existing web render (on the main level, or inside the panel)
oldPanel = PARENT.op('polyscope_panel')
source = PARENT.op('webrender1') or (oldPanel and oldPanel.op('webrender1'))
if source:
    URL = source.par.url.eval() or URL
    SIZE = (source.par.resolutionw.eval(), source.par.resolutionh.eval())
x, y = (oldPanel.nodeX, oldPanel.nodeY) if oldPanel else (source.nodeX, source.nodeY) if source else (0, 0)

for name in ('polyscope_panel', 'polyscope_window', 'polyscope_button'):
    if PARENT.op(name):
        PARENT.op(name).destroy()
if PARENT.op('webrender1'):
    PARENT.op('webrender1').destroy()

# --- the panel, with the web page inside
panel = PARENT.create(containerCOMP, 'polyscope_panel')
panel.nodeX, panel.nodeY = x, y
panel.par.w, panel.par.h = SIZE

web = panel.create(webrenderTOP, 'webrender1')
web.par.active = True  # off by default: a new Web Render TOP loads nothing
web.par.url = URL
web.par.outputresolution = 'custom'
web.par.resolutionw, web.par.resolutionh = SIZE
panel.par.top = web  # background: the web page

# mouse press and release: as events, so a quick click (shorter than a frame) isn't lost
click = panel.create(panelexecuteDAT, 'click')
click.nodeX, click.nodeY = 0, -200
click.text = '''def onOffToOn(panelValue):
    if panelValue.name == 'lselect':
        p = parent().panel
        parent().store('down', True)
        op('webrender1').interactMouse(float(p.u), float(p.v), left=True)

def onOnToOff(panelValue):
    if panelValue.name == 'lselect':
        p = parent().panel
        parent().store('down', False)
        op('webrender1').interactMouse(float(p.u), float(p.v), left=False)
'''
click.par.panels = panel.path
click.par.panelvalue = 'lselect'
click.par.offtoon = True
click.par.ontooff = True
click.par.valuechange = False

# mouse moves and drags: every frame while the mouse is over the panel or a button is down
mouse = panel.create(executeDAT, 'mouse')
mouse.nodeX, mouse.nodeY = 0, -350
mouse.text = '''def onFrameStart(frame):
    p = parent().panel
    down = parent().fetch('down', False)
    if p.inside or down:
        op('webrender1').interactMouse(float(p.u), float(p.v), left=down)
'''
mouse.par.framestart = True

# keyboard: keys go to the page while the mouse is over the panel
keyboard = panel.create(keyboardinDAT, 'keyboard')
keyboard.nodeX, keyboard.nodeY = 0, -500
keys = keyboard.par.callbacks.eval()  # TouchDesigner creates this DAT itself
if keys is None:
    keys = panel.create(textDAT, 'keyboard_callbacks')
    keyboard.par.callbacks = keys
keys.nodeX, keys.nodeY = 200, -500
keys.text = '''def onKey(dat, keyInfo):
    k = keyInfo
    if k.state and parent().panel.inside:
        op('webrender1').sendKey(k.key, char=k.character or None,
                                 shift=k.shift, alt=k.alt, ctrl=k.ctrl, cmd=k.cmd)

def onShortcut(dat, shortcutName, time):
    return
'''

# --- the window and the button that opens / closes it (like button1 and /perform)
window = PARENT.create(windowCOMP, 'polyscope_window')
window.nodeX, window.nodeY = x + 200, y
window.par.winop = panel
window.par.title = 'PolyScope'
window.par.winw, window.par.winh = SIZE
window.par.justifyoffsetto = 'primarydisplay'
window.par.justifyh = 'center'
window.par.justifyv = 'center'
window.par.winopen.expr = "op('polyscope_button').par.value0"
window.par.winclose.expr = "not op('polyscope_button').par.value0"

button = PARENT.copy(PARENT.op('button1'), name='polyscope_button')
button.nodeX, button.nodeY = x, y - 300
button.par.label = 'open/close PolyScope'
button.par.value0 = False

print('PolyScope built:', panel.path, window.path, button.path, f'{SIZE[0]}x{SIZE[1]}', URL)
print('errors:', [(o.path, o.errors()) for o in [panel, window, button] + panel.children if o.errors()])
