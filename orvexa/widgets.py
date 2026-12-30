"""Native Qt components: icons, metric cards, orbital hero and painted charts."""
from pathlib import Path
from datetime import datetime
from bisect import bisect_left
from functools import lru_cache
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QIcon, QLinearGradient, QFont, QBrush
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QLabel, QFrame, QPushButton, QHBoxLayout, QVBoxLayout, QSizePolicy, QToolTip, QSpinBox, QDoubleSpinBox, QStyle, QStyleOptionSpinBox, QCheckBox, QStyleOptionButton
from .charts import plot_samples
from .theme import COLORS,TEXT,MUTED,ACCENT,WARN

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
CYAN = ACCENT
ICONS = {
 'grid': '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
 'pulse': '<path d="M2 12h5l3-8 4 16 3-8h5"/>',
 'spark': '<path d="m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4L12 3ZM20 2v4m-2-2h4"/>',
 'dumbbell': '<path d="m7 7 10 10M4 11l7-7M13 20l7-7M2 8l6-6m8 20 6-6M3 6l3-3m12 18 3-3"/>',
 'file': '<path d="M14 3H5v18h14V8l-5-5Zm0 0v6h5M8 13h8m-8 4h6"/>',
 'gear': '<path d="m9 3-1 3-3 1-2 4 2 2 1 4 3 1 2 3 4-1 1-3 3-1 2-4-2-2-1-4-3-1-2-3-4 1Z"/><circle cx="12" cy="12" r="3"/>',
 'heart': '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',
 'drop': '<path d="M12 2S4 11 4 15a8 8 0 0 0 16 0c0-4-8-13-8-13Z"/><path d="M8 15a4 4 0 0 0 4 4"/>',
 'temp': '<path d="M9 14.5V5a3 3 0 0 1 6 0v9.5a5 5 0 1 1-6 0Z"/><path d="M12 8v10"/>',
 'moon': '<path d="M21 13a9 9 0 0 1-10-10A9 9 0 1 0 21 13Z"/>',
 'check': '<path d="m5 12 4 4L19 6"/>',
 'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 'plus': '<path d="M12 5v14M5 12h14"/>',
 'arrow': '<path d="M4 12h16m-6-6 6 6-6 6"/>',
 'play': '<path d="m8 4 12 8-12 8V4Z"/>',
 'pause': '<path d="M8 4v16M16 4v16"/>',
 'shield': '<path d="m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6l8-4Z"/><path d="m8 12 3 3 5-6"/>',
 'cycle': '<circle cx="5" cy="17" r="4"/><circle cx="19" cy="17" r="4"/><path d="m5 17 5-9 9 9H5l8-12h3M7 5h5"/>',
 'move': '<circle cx="14" cy="4" r="2"/><path d="m10 9 5-2 2 5 4 1M4 13l5-2 4 3-3 7m3-7 5 5M9 11l1-2"/>',
 'download': '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
 'help': '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5m0 3h.01"/>',
}

@lru_cache(maxsize=128)
def make_icon(name, color='#8b9eb5', size=24):
    markup = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, ICONS["spark"])}</svg>'
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(markup.encode()).render(painter)
    painter.end()
    return QIcon(pix)

@lru_cache(maxsize=4)
def asset_pixmap(name):
    return QPixmap(str(ASSETS / name))

def label(text, size=12, color='#d7e4f1', bold=False, wrap=False):
    widget = QLabel(str(text))
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(wrap)
    # Role-based legibility, including legacy callers that requested tiny text.
    if size <= 10:
        size = 12
    if color in {'#57778e','#536f88','#637f99','#6f8da5','#598393','#6e91aa','#7897b0','#687f95','#66889f','#68849c','#66859b','#618198','#68859d','#738fa6','#3f627b'}:
        color = '#9caec1'
    widget.setStyleSheet(f'color:{color};font-size:{size}px;font-weight:{600 if bold else 400};background:transparent;border:none;')
    return widget

def button(text, callback=None, icon=None, primary=False, secondary=False):
    widget = QPushButton(text)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setMinimumHeight(44 if primary else 42)
    if primary:
        widget.setProperty('kind', 'primary')
    if secondary:
        widget.setProperty('kind', 'secondary')
    if icon:
        widget.setIcon(make_icon(icon, '#08212d' if primary else '#aabdce', 18))
        widget.setIconSize(QSize(20, 20))
    if callback:
        widget.clicked.connect(lambda checked=False: callback())
    return widget

def row(*widgets, spacing=12):
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for widget in widgets:
        if widget is None:
            layout.addStretch()
        elif isinstance(widget, (QHBoxLayout, QVBoxLayout)):
            layout.addLayout(widget)
        else:
            layout.addWidget(widget)
    return layout

class CheckBox(QCheckBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        if self.isChecked():
            option=QStyleOptionButton();self.initStyleOption(option)
            rect=self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator,option,self)
            p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(QPen(QColor('#071A21'),2))
            p.drawLine(QPointF(rect.left()+3,rect.center().y()),QPointF(rect.center().x()-1,rect.bottom()-4))
            p.drawLine(QPointF(rect.center().x()-1,rect.bottom()-4),QPointF(rect.right()-3,rect.top()+4))

class _SpinArrows:
    def wheelEvent(self,event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self,event):
        super().paintEvent(event)
        option=QStyleOptionSpinBox()
        self.initStyleOption(option)
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for control,direction,enabled in ((QStyle.SubControl.SC_SpinBoxUp,-1,self.value()<self.maximum()),
                                          (QStyle.SubControl.SC_SpinBoxDown,1,self.value()>self.minimum())):
            center=self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox,option,control,self).center()
            painter.setPen(QPen(QColor('#b9d1df' if enabled and self.isEnabled() else '#708494'),1.6))
            painter.drawLine(QPointF(center.x()-4,center.y()-direction*2),QPointF(center.x(),center.y()+direction*2))
            painter.drawLine(QPointF(center.x(),center.y()+direction*2),QPointF(center.x()+4,center.y()-direction*2))

class SpinBox(_SpinArrows,QSpinBox):
    pass

class DoubleSpinBox(_SpinArrows,QDoubleSpinBox):
    pass

class Card(QFrame):
    def __init__(self, parent=None, padding=20):
        super().__init__(parent)
        self.setObjectName('Card')
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(padding, padding, padding, padding)
        self.box.setSpacing(12)

class Hero(QWidget):
    """Quiet mission image; every displayed data-source fact comes from the app."""
    def __init__(self, name, concerns=False, parent=None, source='No saved measurements',role=''):
        super().__init__(parent)
        self.setMinimumHeight(155)
        self.image = asset_pixmap('earth.jpg')
        box = QVBoxLayout(self)
        box.setContentsMargins(25, 15, 25, 15)
        box.setSpacing(5)
        box.addWidget(label('Crew profile', 11, '#8cd2d6', True))
        headline = label(name, 29, '#f0f8ff', True)
        headline.setMaximumWidth(490)
        headline.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        box.addWidget(headline)
        box.addWidget(label(role,14,MUTED,wrap=True))
        box.addWidget(label(source,13,TEXT,wrap=True))
        box.addStretch()
        self.pill = label('Medical review required' if concerns else 'Manual entry | No sensors connected', 13, '#e4b672' if concerns else '#9acbd0')
        box.addWidget(self.pill)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 20, 20)
        p.setClipPath(path)
        p.fillPath(path, QColor('#112235'))
        if not self.image.isNull():
            width = max(1, int(self.width()*.66))
            scaled = self.image.scaled(width,self.height(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(self.width()-scaled.width(), (self.height()-scaled.height())//2, scaled)
        grad = QLinearGradient(0,0,self.width(),0)
        grad.setColorAt(0,QColor('#112235'))
        grad.setColorAt(.42,QColor(17,34,53,255))
        grad.setColorAt(.76,QColor(17,34,53,50))
        grad.setColorAt(1,QColor(17,34,53,15))
        p.fillRect(self.rect(),grad)
        p.setClipping(False)
        p.setPen(QPen(QColor('#344659'),1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect,20,20)

class Sparkline(QWidget):
    def __init__(self, values, color=CYAN, parent=None,timestamps=None):
        super().__init__(parent)
        self.samples = plot_samples(values,timestamps,limit=80)
        self.values = [value for _, value in self.samples]
        self.color = color
        self.setMinimumSize(55, 24)
        self.setMaximumHeight(26)

    def paintEvent(self, event):
        if not self.values:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        low, high = min(self.values), max(self.values)
        span = max(high-low, .1)
        pts = [QPointF(3+x*(self.width()-6), self.height()-6-(v-low)/span*(self.height()-13)) for x,v in self.samples]
        path = QPainterPath(pts[0])
        for i,point in enumerate(pts[1:],1):
            if self.samples[i][0]-self.samples[i-1][0]>.5:path.moveTo(point)
            else:path.lineTo(point)
        p.setPen(QPen(QColor(self.color), 1.5))
        p.drawPath(path)
        p.setBrush(QColor(self.color))
        p.drawEllipse(pts[-1], 2, 2)

class MetricCard(Card):
    clicked = Signal()
    def __init__(self, title, value, unit, baseline, icon_name, color, values, note, warning=False, compact=False, selected=False,timestamps=None):
        super().__init__(padding=16)
        self.setObjectName('Metric')
        self.setMinimumHeight(92 if compact else 156)
        self.setMinimumWidth(136)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f'{title}, {value} {unit}, {note}. View trend')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("selected",selected)
        self.box.setSpacing(4)
        ic = QLabel()
        ic.setPixmap(make_icon(icon_name,color,19).pixmap(19,19))
        self.box.addLayout(row(ic,label(title,15,color,True),None,spacing=7))
        values_row = QHBoxLayout()
        values_row.setSpacing(5)
        values_row.addWidget(label(value,26 if compact else 38,TEXT,True))
        values_row.addWidget(label(unit,12,'#9caec1'),alignment=Qt.AlignmentFlag.AlignVCenter)
        values_row.addStretch()
        self.box.addLayout(values_row)
        if compact:
            if selected:self.box.addWidget(label('Selected',12,color,True))
        else:
            if values:self.box.addWidget(Sparkline(values,color,timestamps=timestamps))
            else:self.box.addWidget(label('No saved observations',12,MUTED))
            self.box.addWidget(label(note,12,WARN if warning else MUTED,True,wrap=True))
            self.box.addWidget(label(baseline,12,MUTED,wrap=True))

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Space):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

class HealthChart(QWidget):
    def __init__(self, values, labels, baseline=61, unit='bpm', demo=True, parent=None, timestamps=None,color=CYAN,gap_fraction=.5):
        super().__init__(parent)
        self.color=color
        self.gap_fraction=gap_fraction
        self.values = values
        self.labels = labels
        self.baseline = baseline
        self.unit = unit
        self.demo = demo
        self.samples = plot_samples(values, timestamps, limit=600)
        self.timestamps = list(timestamps or [])
        self.selected = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('Metric trend. Select an observed point with left or right arrow.')
        spread = max(max(values)-min(values), 4 if unit=='bpm' else .5) if values else 4
        self.low = min(min(values), baseline) - spread*.45 if values else baseline-spread
        self.high = max(max(values), baseline) + spread*.45 if values else baseline+spread
        self.setMinimumHeight(175)
        self.setMinimumWidth(285)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        left, top, right, bottom = 42, 17, self.width()-20, self.height()-32
        if not self.samples:
            p.setFont(QFont('Segoe UI',11))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(8,8,self.width()-16,self.height()-16),Qt.AlignmentFlag.AlignCenter|Qt.TextFlag.TextWordWrap,'No observations in this period')
            return
        low, high = self.low, self.high
        y = lambda v: bottom-(v-low)/(high-low)*(bottom-top)
        p.setFont(QFont('Segoe UI', 9))
        for i in range(4):
            yy = top+i*(bottom-top)/3
            p.setPen(QPen(QColor('#223348'),1,Qt.PenStyle.DotLine))
            p.drawLine(QPointF(left,yy),QPointF(right,yy))
            p.setPen(QColor('#9caec1'))
            val = high-i*(high-low)/3
            p.drawText(QRectF(0, yy-8, 36, 16), Qt.AlignmentFlag.AlignRight, f'{val:.0f}' if self.unit == 'bpm' else f'{val:.1f}')
        if self.samples:
            p.setPen(QPen(QColor('#496779'),1,Qt.PenStyle.DashLine))
            p.drawLine(QPointF(left,y(self.baseline)),QPointF(right,y(self.baseline)))
        if not self.samples:
            p.setPen(QColor('#829fb6'))
            p.drawText(QRectF(left,top,right-left,bottom-top),Qt.AlignmentFlag.AlignCenter,'No measurements for the selected period')
            return
        points = [QPointF(left+x*(right-left),y(value)) for x,value in self.samples]
        path=QPainterPath(points[0])
        for i,point in enumerate(points[1:],1):
            if self.samples[i][0]-self.samples[i-1][0]>self.gap_fraction:path.moveTo(point)
            else:path.lineTo(point)
        p.setPen(QPen(QColor(self.color),2.3))
        p.drawPath(path)
        p.setBrush(QColor(self.color))
        for i,point in enumerate(points):
            if len(points)<=40 or i==len(points)-1:p.drawEllipse(point,2.4,2.4)
        if self.selected is not None and 0 <= self.selected < len(points):
            point=points[self.selected]
            p.setPen(QPen(QColor('#7c9fa7'),1,Qt.PenStyle.DashLine))
            p.drawLine(QPointF(point.x(),top),QPointF(point.x(),bottom))
            p.setPen(QPen(QColor(self.color),2))
            p.setBrush(QColor('#101a28'))
            p.drawEllipse(point,5,5)
        p.setPen(QColor('#9caec1'))
        labels = self.labels
        for i,tick in enumerate(labels):
            position,text = tick if isinstance(tick,tuple) else (i/max(1,len(labels)-1),tick)
            xx = left+position*(right-left) if len(labels)>1 else (left+right)/2
            alignment = Qt.AlignmentFlag.AlignCenter
            xx = max(35,min(xx,self.width()-40))
            p.drawText(QRectF(xx-38,bottom+10,76,15),alignment,str(text))

    def point_text(self,index):
        x,value=self.samples[index]
        if self.timestamps:
            # Recover the actual timestamp for this plotted observation, not an interpolated time.
            estimate=self.timestamps[0] + x*(self.timestamps[-1]-self.timestamps[0])
            i=bisect_left(self.timestamps,estimate)
            candidates=self.timestamps[max(0,i-1):min(len(self.timestamps),i+1)]
            stamp=min(candidates,key=lambda t:abs(t-estimate))
            when=datetime.fromtimestamp(stamp).strftime('%d %b %Y, %H:%M')
        else:
            when=f'Point {index+1}'
        return f'{"Sample" if self.demo else "Saved measurement"} | Manual entry | {when} | {value:g} {self.unit}'

    def mouseMoveEvent(self,event):
        if self.samples:
            fraction=(event.position().x()-42)/max(1,self.width()-62)
            self.selected=min(range(len(self.samples)),key=lambda i:abs(self.samples[i][0]-fraction))
            QToolTip.showText(event.globalPosition().toPoint(),self.point_text(self.selected),self)
            self.update()

    def leaveEvent(self,event):
        self.selected=None
        QToolTip.hideText()
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self,event):
        if self.samples and event.key() in (Qt.Key.Key_Left,Qt.Key.Key_Right):
            delta=-1 if event.key()==Qt.Key.Key_Left else 1
            self.selected=max(0,min(len(self.samples)-1,(self.selected if self.selected is not None else -1)+delta))
            QToolTip.showText(self.mapToGlobal(self.rect().center()),self.point_text(self.selected),self)
            self.update()
            event.accept()
            return
        super().keyPressEvent(event)
