# FreeCAD 1.1.3 GUI 录制公共部分：打开第一版 PACK V0.3 模型，隐藏试装块，设窗口与相机
import FreeCAD, FreeCADGui as Gui, os, math, json
from PySide import QtCore, QtGui, QtWidgets
from pivy import coin
R = '/Users/linxiansheng/CodexLocal/fcrec-20261119'
def log(*a):
    with open(R + '/log.txt', 'a', encoding='utf-8') as f: f.write(' '.join(str(x) for x in a) + '\n')
def setup(W=1440, H=900):
    mw = Gui.getMainWindow()
    mw.showNormal(); mw.resize(W, H); mw.move(40, 40)
    try: Gui.activateWorkbench('PartWorkbench')
    except Exception as e: log('wb', e)
    doc = FreeCAD.openDocument(R + '/PACK_V03.FCStd')
    Gui.updateGui()
    for o in doc.Objects:
        if o.Name.startswith('DUMMY_') or o.Name == 'FIT_COUPON':
            o.ViewObject.Visibility = False
    v = Gui.ActiveDocument.ActiveView
    try: mw.findChild(QtWidgets.QMdiArea).activeSubWindow().showMaximized()
    except Exception as e: log('mdi', e)
    Gui.updateGui()
    return mw, doc, v
def shell_box(doc):
    bb = None
    for n in ('FRONT_SHELL', 'REAR_SHELL'):
        b = doc.getObject(n).Shape.BoundBox
        bb = b if bb is None else bb.united(b)
    return bb
def set_cam(v, focal, theta, phi, dist, height):
    rot = FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), theta).multiply(FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), phi))
    d = rot.multVec(FreeCAD.Vector(0, 0, -1))
    pos = focal - d * dist
    cam = v.getCameraNode()
    q = rot.Q
    cam.orientation.setValue(coin.SbRotation(q[0], q[1], q[2], q[3]))
    cam.position.setValue(pos.x, pos.y, pos.z)
    cam.focalDistance.setValue(dist)
    if cam.getTypeId() == coin.SoOrthographicCamera.getClassTypeId():
        cam.height.setValue(height)
def grab(mw, path, W=None):
    Gui.updateGui(); QtWidgets.QApplication.processEvents()
    img = mw.grab().toImage()
    if W: img = img.scaledToWidth(W, QtCore.Qt.SmoothTransformation)
    img.save(path)
