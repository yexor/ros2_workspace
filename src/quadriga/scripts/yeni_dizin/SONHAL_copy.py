from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
import random
from datetime import datetime
import sys
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import BatteryState
from std_msgs.msg import Bool
from geometry_msgs.msg import Twist

# painter render hints
_RENDER_HINTS = (
    QPainter.RenderHint.Antialiasing
    | QPainter.RenderHint.HighQualityAntialiasing
    | QPainter.RenderHint.SmoothPixmapTransform
    | QPainter.RenderHint.LosslessImageRendering
    | QPainter.RenderHint.Qt4CompatiblePainting
    | QPainter.RenderHint.NonCosmeticDefaultPen
    | QPainter.RenderHint.TextAntialiasing
)
_dash_board = None

class _DashBoardMain(QWidget):
    """UYARI: Bu özel bir sınıftır. Bunu içe aktarmayın."""
    def __init__(self, parent, size: tuple | list = (1280, 720), hide_creator_button: bool = False,
        do_not_move: bool = False):
        super().__init__()
        # Setting window to no icon, frameless and transparent
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAutoFillBackground(True)
        self.setFixedSize(*size)

        self.oldPos = QCursor().pos()
        self.hide_creator_button = hide_creator_button
        self.do_not_move = do_not_move

        self.initUI()

        self.keys_ = {Qt.Key.Key_W: False, Qt.Key.Key_H: False, Qt.Key.Key_Left: False,
                        Qt.Key.Key_Right: False, Qt.Key.Key_Space: False, Qt.Key.Key_Escape: False}

        self.key_action_timer = QTimer()
        self.key_action_timer.timeout.connect(self.keyAction)
        self.key_action_timer.start(5)

    def initUI(self):
        self.stacked_widget()
        self.dash_board_design()
        self.swidget.setCurrentIndex(0)
        self.dash_board_design_widget.start_up_animation()

    def stacked_widget(self):
        self.swidget = QStackedWidget(self)
        self.swidget.setContentsMargins(0, 0, 0, 0)
        grad = "qlineargradient(spread:pad, x1:0.6, y1:0.4, x2:0.1, y2:0.8, stop:0 {color1}, stop:{value} {color2}, stop:1.0 {color1});".format(
            color1=QColor(0, 0, 0, 100).name(), color2=QColor(13, 13, 13).name(), value=0.5)
        self.setStyleSheet("background-color: #121212;")  # Tesla tarzı koyu tema
        self.swidget.setFixedSize(self.width(), self.height())

    def dash_board_design(self):
        self.dash_board_design_widget = _DashBoardContolsDesign(self.swidget)
        self.swidget.addWidget(self.dash_board_design_widget)

    def mouseDoubleClickEvent(self, event):
        pass

    def mousePressEvent(self, event):
        if not self.do_not_move: self.oldPos = event.globalPos()

    def mouseMoveEvent(self, event):
        if not self.do_not_move:
            delta = QPoint(event.globalPos() - self.oldPos)
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.oldPos = event.globalPos()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            QCoreApplication.instance().quit()

    def customKeyPressEvent(self, event):
        # indicator
        if event.key() == Qt.Key.Key_Left:
            self.keys_[event.key()] = True
            self.dash_board_design_widget.indicator_triger(0)
        if event.key() == Qt.Key.Key_Right:
            self.keys_[event.key()] = True
            self.dash_board_design_widget.indicator_triger(1)
        
        # horn
        if event.key() == Qt.Key.Key_H or self.keys_[Qt.Key.Key_H]:
            self.keys_[event.key()] = True

        # speedometer
        if event.key() == Qt.Key.Key_W or self.keys_[Qt.Key.Key_W]:
            self.keys_[event.key()] = True

        # break
        if event.key() == Qt.Key.Key_Space or self.keys_[Qt.Key.Key_Space]:
            self.keys_[event.key()] = True
    
    def customKeyReleaseEvent(self, event):
        # indicator
        if event.key() == Qt.Key.Key_Left and not event.isAutoRepeat():
            self.keys_[event.key()] = False
        if event.key() == Qt.Key.Key_Right and not event.isAutoRepeat():
            self.keys_[event.key()] = False
        
        # speedometer
        if event.key() == Qt.Key.Key_W and not event.isAutoRepeat():
            self.keys_[event.key()] = False
            self.dash_board_design_widget.set_accelerator_state(0)

        # horn
        if event.key() == Qt.Key.Key_H and not event.isAutoRepeat():
            self.keys_[event.key()] = False
            self.dash_board_design_widget.set_horn_state(0)

        # break
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.keys_[event.key()] = False
            self.dash_board_design_widget.set_break_state(0)

    def keyAction(self):
        if any(self.keys_.values()):
            # horn
            if self.keys_[Qt.Key.Key_H]:
                self.dash_board_design_widget.set_horn_state(1)

            # speedometer
            if self.keys_[Qt.Key.Key_W]:
                self.dash_board_design_widget.set_accelerator_state(1)

            # break
            if self.keys_[Qt.Key.Key_Space]:
                self.dash_board_design_widget.set_break_state(1)
   
    def eventFilter(self, source, event):
        if event.type() == QEvent.Type.KeyPress:
            self.customKeyPressEvent(event)
        if event.type() == QEvent.Type.KeyRelease:
            if not event.isAutoRepeat():
                self.customKeyReleaseEvent(event)

        return super().eventFilter(source, event)


class _DashBoardContolsDesign(QWidget):
    """UYARI: Bu özel bir sınıftır. Bunu içe aktarmayın."""
    def __init__(self, parent=None):
        super(_DashBoardContolsDesign, self).__init__(parent)
        self.parent_ = parent
        self.resize(self.parent_.size())
        self.setContentsMargins(0, 0, 0, 0)

        self.header_properties()
        self.indicators_properties()
        self.horn_properties()
        self.charge_properties()
        self.break_properties()
        self.accelerator_properties()
        self.speedometer_properties()
        self.battery_properties()
        self.horn_rect = None  # Korna simgesinin konumu için

    def header_properties(self):
        self.header_border_color_lst = (QColorConstants.Svg.orchid, QColorConstants.Svg.red)
        self.header_border_color = 0

        self.show_time = 0
        self.time_update_timer = QTimer()
        self.time_update_timer.timeout.connect(lambda: self.repaint())
        self.time_update_timer.start(1000)

        # drawing boarder
        header_trans = QTransform()
        header_trans.scale(self.width()*0.012, self.height()*0.008)
        header_boarder = QPolygonF((QPointF(10, 10), QPointF(15, 10), QPointF(25, 25), 
                                QPointF(55, 25), QPointF(65, 10), QPointF(70, 10),
                                QPointF(60, 30), QPointF(20, 30)))
        self.scaled_header_border = header_trans.map(header_boarder)
        scaled_header_border_bounding_rect = QRect(self.scaled_header_border.boundingRect().toRect())
        self.scaled_header_border.translate(self.rect().center()-scaled_header_border_bounding_rect.center())
        self.scaled_header_border.translate(0, -self.rect().height()*0.5+scaled_header_border_bounding_rect.height()*0.5)

        # drawing inner
        header_inner = QPolygonF((QPointF(15, 10), QPointF(25, 25),
                                QPointF(55, 25), QPointF(65, 10)))
        self.scaled_header_inner = header_trans.map(header_inner)
        scaled_header_inner_bounding_rect = QRect(self.scaled_header_inner.boundingRect().toRect())
        self.scaled_header_inner.translate(self.rect().center()-scaled_header_inner_bounding_rect.center())
        self.scaled_header_inner.translate(0, -self.rect().height()*0.5+scaled_header_inner_bounding_rect.height()*0.5)

    def header_painting(self, painter: QPainter):
        # drawing boarder
        painter.setPen(QPen(QColor(255, 255, 255), round(self.width() * 0.0012)))  # Tesla'nın beyaz çizgi stili
        painter.setBrush(QBrush(self.header_border_color_lst[self.header_border_color], Qt.BrushStyle.Dense4Pattern))
        painter.drawPolygon(self.scaled_header_border)

        # drawing inner
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(76, 97, 78, 100)))
        painter.drawPolygon(self.scaled_header_inner)

        painter.setPen(QPen(QGradient(QGradient.Preset.Blessing), round(self.width()*0.0012), join=Qt.PenJoinStyle.MiterJoin))
        painter.drawPolygon(self.scaled_header_border)

        # drawing time
        now = datetime.now()
        time_font = QFont("Tesla Display", 0, 0, False)  # Eğik yazı kaldırıldı
        time_font.setPixelSize(round(self.width() * 0.04))
        time_fm = QFontMetrics(time_font)
        time_rect = time_fm.boundingRect(now.strftime("%I:%M %p - %d %a"))
        painter.setFont(time_font)

        scaled_header_inner_bounding_rect = self.scaled_header_inner.boundingRect().toRect()
        time_rect.moveCenter(scaled_header_inner_bounding_rect.center())

        painter.setPen(QPen(QColor(255, 255, 255), round(self.width() * 0.0010)))  # Beyaz renk
        if self.show_time: painter.drawText(time_rect, Qt.AlignmentFlag.AlignCenter, now.strftime("%I:%M %p - %a %d"))

    def indicators_properties(self):
        self.indicator_timer = QTimer()
        self.indicator_timer.timeout.connect(self.indicator_blink_animation)

        self.indicator_color_list = (QColorConstants.DarkGreen, QColorConstants.Green)

        self.right_indicator_color = self.indicator_color_list[0]
        self.left_indicator_color = self.indicator_color_list[0]

        self.right_indicator_state = 0
        self.left_indicator_state = 0

        self.right_indicator_blink = 0
        self.left_indicator_blink = 0

        # sol sinyal
        indicator_trans = QTransform()
        indicator_trans.scale(self.width()*0.001, self.height()*0.0015)
        left_idicator = QPolygonF((QPointF(40, 80), QPointF(90, 120), QPointF(90, 100), QPointF(150, 100),
                                    QPointF(150, 60), QPointF(90, 60), QPointF(90, 40)))
        self.scaled_left_idicator = indicator_trans.map(left_idicator)
        self.scaled_left_idicator.translate(-self.scaled_left_idicator.boundingRect().x(), -self.scaled_left_idicator.boundingRect().y())
        self.scaled_left_idicator.translate(self.width()*0.03, self.height()*0.06)

        # sağ sinyal
        rotate_t = QTransform()
        rotate_t.rotate(180, Qt.Axis.YAxis)
        self.scaled_right_idicator = self.scaled_left_idicator
        self.scaled_right_idicator = rotate_t.map(self.scaled_right_idicator)
        self.scaled_right_idicator.translate(-self.scaled_right_idicator.boundingRect().x(), -self.scaled_right_idicator.boundingRect().y())
        self.scaled_right_idicator.translate(self.width()-self.scaled_right_idicator.boundingRect().width()-self.scaled_left_idicator.boundingRect().x(), self.height()*0.06)

    def indicators_painting(self, painter: QPainter):
        # drawing left indicator
        painter.setPen(QPen(self.left_indicator_color, round(self.width()*0.0012), join=Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QBrush(self.left_indicator_color, Qt.BrushStyle.Dense3Pattern))
        painter.drawPolygon(self.scaled_left_idicator)
        
        # drawing right indicator
        painter.setPen(QPen(self.right_indicator_color, round(self.width()*0.0012), join=Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QBrush(self.right_indicator_color, Qt.BrushStyle.Dense3Pattern))
        painter.drawPolygon(self.scaled_right_idicator)

    def indicator_triger(self, indecator):
        if indecator==0: # left indicator
            self.left_indicator_state = not self.left_indicator_state
            print("Sola sinyal", "verildi" if self.left_indicator_state else "kapandı")
        if indecator==1: # right indicator
            self.right_indicator_state = not self.right_indicator_state
            print("Sağa sinyal", "verildi" if self.right_indicator_state else "kapandı")

        if self.right_indicator_state or self.left_indicator_state:
            self.indicator_timer.start(600) # blink indicator interval of 600ms
        else:
            self.indicator_blink_animation()
            self.indicator_timer.stop()
            
    def indicator_blink_animation(self):
        if self.right_indicator_state:
            self.right_indicator_color = self.indicator_color_list[self.right_indicator_blink]
            self.right_indicator_blink = not self.right_indicator_blink
        else:
            self.right_indicator_color = self.indicator_color_list[0]

        if self.left_indicator_state:
            self.left_indicator_color = self.indicator_color_list[self.left_indicator_blink]
            self.left_indicator_blink = not self.left_indicator_blink
        else:
            self.left_indicator_color = self.indicator_color_list[0]

        self.repaint()

    def horn_properties(self):
        self.horn_sound_color_lst = (QColor(67, 13, 13, 200), QGradient(QGradient.Preset.BlackSea))
        self.horn_sound_color_idx = 0
        self.horn_state = 0 # 0 -> off 1 -> on

    def horn_painting(self, painter: QPainter):
        painter.setPen(QPen(QColorConstants.Black, round(self.width()*0.0012)))
        painter.setBrush(QBrush(QGradient(QGradient.Preset.RichMetal)))

        horn_trans = QTransform()
        horn_trans.scale(self.width()*0.0012, self.height()*0.002)

        horn = QPolygonF((QPointF(40, 50), QPointF(60, 50), QPointF(90, 30), QPointF(100, 30),
                        QPointF(100, 100), QPointF(90, 100), QPointF(60, 80), QPointF(40, 80)))

        scaled_horn = horn_trans.map(horn)
        scaled_horn.translate(-scaled_horn.boundingRect().x(), -scaled_horn.boundingRect().y())
        # Korna pozisyonunu aşağı alma (0.7 -> 0.8)
        scaled_horn.translate(self.width()*0.03, self.height()*0.8)
        
        # Modern görünüm için gradient efekti
        horn_gradient = QLinearGradient(
            scaled_horn.boundingRect().topLeft(),
            scaled_horn.boundingRect().bottomRight()
        )
        horn_gradient.setColorAt(0.0, QColor(60, 60, 60))    # Koyu gri
        horn_gradient.setColorAt(0.5, QColor(120, 120, 120)) # Orta gri
        horn_gradient.setColorAt(1.0, QColor(80, 80, 80))    # Gri

        painter.setBrush(QBrush(horn_gradient))
        painter.setPen(QPen(QColor(40, 40, 40), round(self.width()*0.001)))
        painter.drawPolygon(scaled_horn)

        horn_rect = scaled_horn.boundingRect().toRect()

        painter.setPen(QPen(QColorConstants.Gray, round(self.width()*0.0012)))
        painter.drawLine(horn_rect.topRight(), horn_rect.bottomRight())

        painter.setPen(QPen(self.horn_sound_color_lst[self.horn_sound_color_idx], round(self.width()*0.0025), cap=Qt.PenCapStyle.RoundCap))

        sound_rect1 = QRect(0, 0, round(horn_rect.width()*1.5), round(horn_rect.height()*1.5))
        sound_rect1.moveCenter(horn_rect.center())
        sound_rect1.moveRight(round(horn_rect.width()*1.7))
        painter.drawArc(sound_rect1.x(), sound_rect1.y(), sound_rect1.width(), sound_rect1.height(), 35*16, -70*16)
        
        sound_rect2 = QRect(0, 0, round(horn_rect.width()*1.3), round(horn_rect.height()*1.3))
        sound_rect2.moveCenter(horn_rect.center())
        sound_rect2.moveRight(round(horn_rect.width()*1.6))
        painter.drawArc(sound_rect2.x(), sound_rect2.y(), sound_rect2.width(), sound_rect2.height(), 27*16, -55*16)

        sound_rect3 = QRect(0, 0, round(horn_rect.width()*1.2), round(horn_rect.height()*1.2))
        sound_rect3.moveCenter(horn_rect.center())
        sound_rect3.moveRight(round(horn_rect.width()*1.5))
        painter.drawArc(sound_rect3.x(), sound_rect3.y(), sound_rect3.width(), sound_rect3.height(), 17*16, -35*16)

    def set_horn_state(self, val):
        self.horn_sound_color_idx = val
        if self.horn_sound_color_idx != self.horn_state:
            self.repaint()
        self.horn_state = val

    def charge_properties(self):
        self.charge_default_state = 0
        self.charge_state = 0
        self.charge_color_lst = (QColor(67, 13, 13, 200), QGradient(QGradient.Preset.HeavyRain))

    def set_charge_state(self, val):
        self.charge_default_state = val
        self.charge_state = val
        self.repaint()

    def charge_painting(self, painter: QPainter):
        # Şarj yazı tipini ayarlama
        charge_font = QFont("Tesla Display", 0, 0, True)  # Tesla'nın ikonik fontu
        charge_font.setPixelSize(round(self.width()*0.031))
        charge_fm = QFontMetrics(charge_font)
        charge_rect = charge_fm.boundingRect("ŞARJ")
        painter.setFont(charge_font)

        # Şarj yazısının rengi - şarj durumuna göre değişir
        if self.charge_state:  # Şarjdayken
            # Yeşil tonlarında gradyan
            charge_gradient = QLinearGradient(charge_rect.topLeft(), charge_rect.bottomRight())
            charge_gradient.setColorAt(0.0, QColor(0, 255, 0))      # Parlak Yeşil
            charge_gradient.setColorAt(0.5, QColor(0, 200, 0))      # Orta Yeşil
            charge_gradient.setColorAt(1.0, QColor(0, 255, 0))      # Parlak Yeşil
            painter.setPen(QPen(QBrush(charge_gradient), 2))
        else:
            painter.setPen(QColor(180, 180, 180))  # Açık gri
        
        charge_rect.moveTo(self.rect().center()+QPointF(self.rect().width()*0.328, -self.rect().height()*0.07).toPoint())
        painter.drawText(charge_rect, Qt.AlignmentFlag.AlignCenter, "ŞARJ")

    def break_properties(self):
        self.break_state = 0
        self.break_color_lst = (QColor(67, 13, 13, 200), QGradient(QGradient.Preset.ColorfulPeach))

    def set_break_state(self, val):
        self.break_state = val
        self.header_border_color = val
        self.repaint()

    def break_painting(self, painter: QPainter):
        # Fren yazı tipini ayarlama
        break_font = QFont("Tesla Display", 0, 0, True)  # Tesla'nın ikonik fontu
        break_font.setPixelSize(round(self.width()*0.045))
        break_fm = QFontMetrics(break_font)
        break_rect = break_fm.boundingRect("FREN!")
        painter.setFont(break_font)

        # Fren yazısının rengi - fren durumuna göre değişir
        if self.break_state:  # Fren basılıyken
            # Kırmızı tonlarında gradyan
            break_gradient = QLinearGradient(break_rect.topLeft(), break_rect.bottomRight())
            break_gradient.setColorAt(0.0, QColor(255, 0, 0))       # Parlak Kırmızı
            break_gradient.setColorAt(0.5, QColor(200, 0, 0))       # Orta Kırmızı
            break_gradient.setColorAt(1.0, QColor(255, 0, 0))       # Parlak Kırmızı
            painter.setPen(QPen(QBrush(break_gradient), 2))  # Kalınlık arttırıldı
        else:
            painter.setPen(QColor(180, 180, 180))  # Açık gri
        
        break_rect.moveTo(self.rect().center()+QPointF(self.rect().width()*0.345, self.rect().height()*0.1).toPoint())
        painter.drawText(break_rect, Qt.AlignmentFlag.AlignCenter, "FREN!")

    def accelerator_properties(self):
        self.speed_angle_factor = 200/300  # 200 varsayılan azami hız ve 300 kullanılabilir hız göstergesi açısı
        self.speed = 0
        self.accelerator_state = 0
        self.accelerator_color_lst = (QColor(67, 13, 13, 200), QGradient(QGradient.Preset.FruitBlend))

    def set_speed(self, val):
        self.speed = round(val/self.speed_angle_factor) if round(val/self.speed_angle_factor)<=300 else 300
        self.repaint()

    def get_speed(self):
        return round(self.speed*self.speed_angle_factor)

    def set_accelerator_state(self, val):
        self.accelerator_state = val
        if self.speed <= 300 and not self.break_state:
            self.speed += self.speed_angle_factor
            self.repaint()
    
    def accelerator_painting(self, painter: QPainter):
        # Hızlandırıcı yazı tipini ayarlama
        accelerator_font = QFont("Tesla Display", 0, 0, True)  # Tesla'nın ikonik fontu
        accelerator_font.setPixelSize(round(self.width()*0.031))
        accelerator_fm = QFontMetrics(accelerator_font)
        accelerator_rect = accelerator_fm.boundingRect("HIZLAN")
        painter.setFont(accelerator_font)

        # Hızlan yazısının rengi - hızlanma durumuna göre değişir
        if self.accelerator_state:  # Hızlanırken
            # Cyan tonlarında gradyan
            accelerator_gradient = QLinearGradient(accelerator_rect.topLeft(), accelerator_rect.bottomRight())
            accelerator_gradient.setColorAt(0.0, QColor(0, 255, 255))    # Parlak Cyan
            accelerator_gradient.setColorAt(0.5, QColor(0, 200, 200))    # Orta Cyan
            accelerator_gradient.setColorAt(1.0, QColor(0, 255, 255))    # Parlak Cyan
            painter.setPen(QPen(QBrush(accelerator_gradient), 2))
        else:
            painter.setPen(QColor(180, 180, 180))  # Açık gri
        
        accelerator_rect.moveTo(self.rect().center()+QPointF(self.rect().width()*0.3, self.rect().height()*0.3).toPoint())
        painter.drawText(accelerator_rect, Qt.AlignmentFlag.AlignCenter, "HIZLAN")

    def speedometer_properties(self):
        self.speedometer_bounding_rect = QRectF(self.width()*0.173, self.height()*1.01, self.width()*0.4, self.width()*0.4)
        
        self.enable_speedometer_resetter = False # Hız kadranı animasyonu

        self.speedometer_resetter_timer = QTimer()
        self.speedometer_resetter_timer.timeout.connect(self.speedometer_resetter)
        self.speedometer_resetter_timer.start(5)

        self.speed_range = 100
        self.for_loop_count = self.speed_range//20 + 2
        self.angle_to_rotate = 300/(self.speed_range/20)
        self.compromise_angle = 30-self.angle_to_rotate
        self.compromise_angle_half = self.compromise_angle+self.angle_to_rotate/2
        self.enable_sub_number = True

    def set_speedometer_range(self, top_speed):
        if 40 <= top_speed <= 400:
            self.speed_range = int(top_speed-top_speed%-20 if top_speed%20>=10 else top_speed-top_speed%20)
        elif top_speed < 40: self.speed_range = 40
        elif top_speed > 400: self.speed_range = 400

        self.speed_angle_factor = self.speed_range/300
        self.for_loop_count = self.speed_range//20 + 2
        self.angle_to_rotate = 300/(self.speed_range/20)
        self.compromise_angle = 30-self.angle_to_rotate
        self.compromise_angle_half = self.compromise_angle+self.angle_to_rotate/2
        self.enable_sub_number = True if self.speed_range<=260 else False
        self.repaint()

    def set_speedometer_resetter_state(self, val):
        self.enable_speedometer_resetter = val

    def speedometer_resetter(self):
        if self.speed>0 and self.enable_speedometer_resetter:
            if not self.accelerator_state: # hızlandırıcı yayımlandı
                if self.break_state: # frene basıldı
                    self.speed -= 3*self.speed_angle_factor
                else: 
                    self.speed -= self.speed_angle_factor
            if self.break_state: # frene basıldı
                self.speed -= 2*self.speed_angle_factor
            if self.speed<0: self.speed = 0
            self.repaint()

    def speedometer_painting(self, painter: QPainter):
        # Batarya kadranı için kullanılan renkler
        battery_color = QColor(0, 255, 255)  # Neon Cyan
        battery_gradient_color = QColor(255, 0, 128)  # Neon Pembe

        # Kadran için gradyan renk tanımlama
        conicalGradient = QConicalGradient(QPointF(self.speedometer_bounding_rect.width() / 2, self.speedometer_bounding_rect.width() / 2), -59 * 16)
        conicalGradient.setColorAt(0.0, QColor(0, 255, 255))    # Neon Cyan
        conicalGradient.setColorAt(0.5, QColor(255, 0, 128))    # Neon Pembe
        conicalGradient.setColorAt(1.0, QColor(255, 140, 0))    # Neon Turuncu

        inner_dial = self.speedometer_bounding_rect.toRect()
        inner_dial.setSize(QSizeF(self.speedometer_bounding_rect.width()*0.975, self.speedometer_bounding_rect.width()*0.975).toSize())
        inner_dial.moveCenter(self.speedometer_bounding_rect.center().toPoint())
        painter.setPen(QPen(conicalGradient, self.width()*0.02))
        painter.drawArc(inner_dial, -59*16, 298*16)

        # Hız değeri ve km/h yerleştirme
        speed_font = QFont("Tesla Display", 0, 0, True)
        speed_font.setPixelSize(round(self.width() * 0.12))
        painter.setFont(speed_font)
        
        speed_text = str(self.get_speed())
        speed_fm = QFontMetrics(speed_font)
        speed_rect = speed_fm.boundingRect(speed_text)
        
        center_point = self.speedometer_bounding_rect.center()
        adjusted_center = center_point + QPointF(-speed_rect.width() * 0.20, 0)
        speed_rect.moveCenter(adjusted_center.toPoint())
        
        # Hız değeri için gradyan renk oluşturma
        speed_gradient = QLinearGradient(speed_rect.topLeft(), speed_rect.bottomRight())
        speed_gradient.setColorAt(0.0, QColor(0, 255, 255))    # Neon Cyan
        speed_gradient.setColorAt(0.5, QColor(255, 0, 128))    # Neon Pembe
        speed_gradient.setColorAt(1.0, QColor(255, 140, 0))    # Neon Turuncu
        
        painter.setPen(QPen(speed_gradient, 1))
        painter.drawText(speed_rect, Qt.AlignmentFlag.AlignCenter, speed_text)

        # km/h ibaresi için aynı gradyan rengi kullanma
        unit_font = QFont("Tesla Display", 0, 0, True)
        unit_font.setPixelSize(round(self.width() * 0.03))
        painter.setFont(unit_font)
        unit_text = "km/h"
        unit_fm = QFontMetrics(unit_font)
        unit_rect = unit_fm.boundingRect(unit_text)
        
        unit_rect.moveLeft(speed_rect.right() + round(unit_rect.width() * 0.1))
        unit_rect.moveCenter(QPoint(unit_rect.center().x(), speed_rect.center().y() + round(unit_rect.height() * 0.8)))
        painter.setPen(QPen(speed_gradient, 1))
        painter.drawText(unit_rect, Qt.AlignmentFlag.AlignCenter, unit_text)

        # "HIZ" yazısı
        speed_label_font = QFont("Tesla Display", 0, 0, False)  # Eğik yazı kaldırıldı
        speed_label_font.setPixelSize(round(self.width() * 0.05))
        painter.setFont(speed_label_font)
        speed_label_rect = speed_fm.boundingRect("HIZ")
        
        bottom_center = center_point + QPointF(-0.005 * self.speedometer_bounding_rect.width(), self.speedometer_bounding_rect.height() * 0.42)
        speed_label_rect.moveCenter(bottom_center.toPoint())
        painter.setPen(QPen(speed_gradient, 1))
        painter.drawText(speed_label_rect, Qt.AlignmentFlag.AlignCenter, "HIZ")

    def battery_properties(self):
        self.set_battery(100)

    def set_battery(self, val):
        self.battery = 100-round(val/0.555) if round(val/0.555)<=180 else 180
        self.repaint()

    def get_battery(self):
        return 56-round(self.battery*0.555)

    def battery_indicator_painting(self, painter):
        battery_bounding_rect = self.speedometer_bounding_rect.toRect()
        battery_bounding_rect.setSize(QSizeF(battery_bounding_rect.width()*0.82, battery_bounding_rect.width()*0.82).toSize())
        battery_bounding_rect.moveBottomLeft(self.speedometer_bounding_rect.toRect().bottomRight()-QPoint(round(battery_bounding_rect.width()*0.27), 0))

        # inner dial
        inner_dial = QRect(*battery_bounding_rect.getRect())
        inner_dial.setSize(QSizeF(battery_bounding_rect.width()*0.975, battery_bounding_rect.width()*0.975).toSize())
        inner_dial.moveCenter(battery_bounding_rect.center())
        
        painter.setPen(QPen(QColor(255, 50, 0, 190), self.width()*0.015))
        painter.drawArc(inner_dial, -22*16, -34*16)
        painter.setPen(QPen(QColor(224, 210, 13, 210), self.width()*0.015))
        painter.drawArc(inner_dial, 14*16, -34*16)
        painter.setPen(QPen(QColor(66, 245, 66, 190), self.width()*0.015))
        painter.drawArc(inner_dial, 121*16, -104*16)

        # Batarya değerini merkeze yerleştirme
        battery_font = QFont("Tesla Display", 0, 0, True)
        battery_font.setPixelSize(round(self.width() * 0.07))
        painter.setFont(battery_font)
        
        # Sadece sayıyı çiz
        battery_text = str(self.get_battery())
        battery_fm = QFontMetrics(battery_font)
        battery_rect = battery_fm.boundingRect(battery_text)
        battery_rect.moveCenter(battery_bounding_rect.center())

        # Batarya değeri için renk belirleme
        battery_value = self.get_battery()
        if battery_value > 40:
            battery_color = QColor(66, 245, 66)  # Yeşil
        elif battery_value > 20:
            battery_color = QColor(224, 210, 13)  # Sarı
        else:
            battery_color = QColor(255, 50, 50)  # Kırmızı
        
        painter.setPen(QPen(battery_color))
        painter.drawText(battery_rect, Qt.AlignmentFlag.AlignCenter, battery_text)

        # % işareti için küçük font
        percent_font = QFont("Tesla Display", 0, 0, True)
        percent_font.setPixelSize(round(self.width() * 0.03))
        painter.setFont(percent_font)
        percent_text = "%"
        percent_fm = QFontMetrics(percent_font)
        percent_rect = percent_fm.boundingRect(percent_text)
        
        # % işaretini sayının sağ üstüne yerleştir
        percent_rect.moveLeft(battery_rect.right() + round(percent_rect.width() * 0.15))
        percent_rect.moveCenter(QPoint(percent_rect.center().x(), battery_rect.center().y() + round(percent_rect.height() * 0.4)))
        painter.setPen(QPen(battery_color))
        painter.drawText(percent_rect, Qt.AlignmentFlag.AlignCenter, percent_text)

        # "BATARYA" yazısı - sabit pozisyon
        battery_label_font = QFont("Tesla Display", 0, 0, False)
        battery_label_font.setPixelSize(round(self.width() * 0.035))
        painter.setFont(battery_label_font)
        battery_label_rect = battery_fm.boundingRect("BATARYA")
        
        # Sabit merkez pozisyonu hesaplama - sola kaydırma için X koordinatına negatif offset eklendi
        fixed_center = battery_bounding_rect.center() + QPointF(-battery_bounding_rect.width() * 0.05, battery_bounding_rect.height() * 0.41)
        battery_label_rect.moveCenter(fixed_center.toPoint())
        painter.setPen(QPen((battery_color)))
        painter.drawText(battery_label_rect, Qt.AlignmentFlag.AlignCenter, "BATARYA")

    def start_up_animation(self):
        self.other_visible = False

        indicator_animation = QVariantAnimation(self)
        indicator_animation.setStartValue(self.width())
        indicator_animation.setEndValue(round(self.width()*0.03))
        indicator_animation.valueChanged.connect(self.indicator_animation)
        indicator_animation.setDuration(500)

        header_animation = QVariantAnimation(self)
        header_animation.setStartValue(0)
        header_animation.setEndValue(round(self.scaled_header_border.boundingRect().height()))
        header_animation.valueChanged.connect(self.header_animation)
        header_animation.setDuration(300)

        speedometer_popup_animation = QVariantAnimation(self)
        speedometer_popup_animation.setStartValue(round(self.height()*1.01))
        speedometer_popup_animation.setEndValue(round(self.height()*0.2))
        speedometer_popup_animation.valueChanged.connect(self.speedometer_popup_animation)
        speedometer_popup_animation.finished.connect(self.other_popup_animation)
        speedometer_popup_animation.setDuration(500)

        speedometer_animation1 = QVariantAnimation(self)
        speedometer_animation1.setStartValue(0)
        speedometer_animation1.setEndValue(300)
        speedometer_animation1.valueChanged.connect(self.speedometer_animation)
        speedometer_animation1.setDuration(1000)

        speedometer_animation2 = QVariantAnimation(self)
        speedometer_animation2.setStartValue(300)
        speedometer_animation2.setEndValue(0)
        speedometer_animation2.valueChanged.connect(self.speedometer_animation)
        speedometer_animation2.setDuration(1000)

        check_all_state_animation = QVariantAnimation(self)
        check_all_state_animation.currentLoopChanged.connect(self.check_all_state_animation)
        check_all_state_animation.setDuration(200)
        check_all_state_animation.setLoopCount(10)

        sa_speeddial_group = QSequentialAnimationGroup(self)
        sa_speeddial_group.addAnimation(speedometer_animation1)
        sa_speeddial_group.insertPause(1, 50)
        sa_speeddial_group.addAnimation(speedometer_animation2)

        pa_group = QParallelAnimationGroup(self)
        pa_group.addAnimation(check_all_state_animation)
        pa_group.addAnimation(sa_speeddial_group)

        sa_group = QSequentialAnimationGroup(self)
        sa_group.addAnimation(indicator_animation)
        sa_group.addAnimation(header_animation)
        sa_group.addAnimation(speedometer_popup_animation)
        sa_group.addAnimation(pa_group)
        sa_group.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def indicator_animation(self, pos):
        self.scaled_header_border.translate(0, -self.scaled_header_border.boundingRect().y()-self.scaled_header_border.boundingRect().height())
        self.scaled_header_inner.translate(0, -self.scaled_header_inner.boundingRect().y()-self.scaled_header_border.boundingRect().height())
        # sola dönüş
        self.scaled_left_idicator.translate(-self.scaled_left_idicator.boundingRect().x(), -self.scaled_left_idicator.boundingRect().y())
        self.scaled_left_idicator.translate(pos, self.height()*0.06)
        # sağa dönüş
        self.scaled_right_idicator.translate(-self.scaled_right_idicator.boundingRect().x(), -self.scaled_right_idicator.boundingRect().y())
        self.scaled_right_idicator.translate(self.width()-self.scaled_right_idicator.boundingRect().width()-self.scaled_left_idicator.boundingRect().x(), self.height()*0.06)
        self.repaint()

    def header_animation(self, pos):
        self.scaled_header_border.translate(0, -self.scaled_header_border.boundingRect().y()-self.scaled_header_border.boundingRect().height())
        self.scaled_header_inner.translate(0, -self.scaled_header_inner.boundingRect().y()-self.scaled_header_border.boundingRect().height())
        self.scaled_header_border.translate(0, pos)
        self.scaled_header_inner.translate(0, pos)
        self.repaint()

    def speedometer_popup_animation(self, pos):
        self.speedometer_bounding_rect.moveTop(pos)
        self.repaint()

    def other_popup_animation(self):
        self.other_visible = True
        self.repaint()

    def speedometer_animation(self, val):
        self.speed = val
        self.repaint()

    def check_all_state_animation(self, loop_count):
        if loop_count == 1:
            self.show_time = 1
        elif loop_count == 2:
            self.left_indicator_color = self.indicator_color_list[1]
        elif loop_count == 3:
            self.left_indicator_color = self.indicator_color_list[0]
            self.header_border_color = 1
        elif loop_count == 4:
            self.header_border_color = 0
            self.right_indicator_color = self.indicator_color_list[1]
        elif loop_count == 5:
            self.right_indicator_color = self.indicator_color_list[0]
            self.set_horn_state(1)
        elif loop_count == 6:
            self.set_horn_state(0)
            self.charge_state = 1
        elif loop_count == 7:
            if not self.charge_default_state:
                self.charge_state = 0
            self.break_state = 1
        elif loop_count == 8:
            self.break_state = 0
            self.accelerator_state = 1
        elif loop_count == 9:
            self.accelerator_state = 0
        self.repaint()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(_RENDER_HINTS, True)

        # Modern gradient arka plan
        gradient = QLinearGradient(self.rect().topLeft(), self.rect().bottomRight())
        gradient.setColorAt(0.0, QColor(18, 18, 18))    # Koyu gri
        gradient.setColorAt(0.5, QColor(28, 28, 28))    # Orta gri
        gradient.setColorAt(1.0, QColor(15, 15, 15))    # Daha koyu gri
        painter.fillRect(self.rect(), gradient)

        self.header_painting(painter)
        self.indicators_painting(painter)
        if self.other_visible:
            self.horn_painting(painter)
            self.charge_painting(painter)
            self.break_painting(painter)
            self.accelerator_painting(painter)
        self.speedometer_painting(painter) 
        self.battery_indicator_painting(painter)

    def get_horn_rect(self):
        """Korna simgesinin konumunu döndür"""
        if self.horn_rect is None:
            # Korna simgesinin konumunu hesapla
            horn_trans = QTransform()
            horn_trans.scale(self.width()*0.0012, self.height()*0.002)
            horn = QPolygonF((QPointF(40, 50), QPointF(60, 50), QPointF(90, 30), QPointF(100, 30),
                            QPointF(100, 100), QPointF(90, 100), QPointF(60, 80), QPointF(40, 80)))
            scaled_horn = horn_trans.map(horn)
            scaled_horn.translate(-scaled_horn.boundingRect().x(), -scaled_horn.boundingRect().y())
            scaled_horn.translate(self.width()*0.03, self.height()*0.8)
            self.horn_rect = scaled_horn.boundingRect().toRect()
        return self.horn_rect


class _DashBoardControls(QObject):
    """WARNING: This is a private class. do not import this."""
    set_speedometer_range_sig = pyqtSignal(int)
    accelerator_sig = pyqtSignal(int)
    set_current_speed_signal = pyqtSignal(int)
    set_speedometer_resetter_sig = pyqtSignal(int)
    break_sig = pyqtSignal(int)
    horn_sig = pyqtSignal(int)
    indicator_sig = pyqtSignal(int)
    set_battery_remaining_power_sig = pyqtSignal(int)
    charging_sig = pyqtSignal(int)
 
    def __init__(self, parent=None):
        super().__init__(parent)

        global _dash_board

        self.required_values()

        # Başlangıç hız ve hedef hız değişkenlerini tanımlıyoruz.
        self.current_speed = 0
        self.target_speed = 0

        # Batarya için ivme değişkenleri
        self.current_battery = 0
        self.target_battery = 0

        if _dash_board is not None:
            self.dash_board = _dash_board
            self.startup_values_setter()
            if __name__ == "__main__":  # for install default key event if dashboard called in main thread
                self.dash_board.installEventFilter(self.dash_board)
            self.all_connector()

    def required_values(self):  # BURASI AYAR BÖLGESİ ÖNEMLİ ----------------------
        # default keys to prevent error
        self.keys_ = {Qt.Key.Key_W: False, Qt.Key.Key_H: False, Qt.Key.Key_Left: False,
                      Qt.Key.Key_Right: False, Qt.Key.Key_Space: False, Qt.Key.Key_Escape: False}
        self.dashboard_height = 720
        self.dashboard_width = 1280
        self.speedometer_topspeed = 100
        self.battery_level = 100
        self.charging_state = 0  # off

    def startup_values_setter(self):
        self.keys_ = self.dash_board.keys_  # original keys
        self.dash_board.dash_board_design_widget.set_speedometer_range(self.speedometer_topspeed)
        self.dash_board.dash_board_design_widget.set_battery(self.battery_level)
        self.dash_board.dash_board_design_widget.set_charge_state(self.charging_state)

    def launch_dashboard(self):
        app = QApplication(sys.argv)
        self.dash_board = _DashBoardMain(None, (self.dashboard_width, self.dashboard_height))
        self.startup_values_setter()
        if __name__ == "__main__":
            self.dash_board.installEventFilter(self.dash_board)
        self.all_connector()
        self.dash_board.show()

        self.simulation_timer = QTimer()
        self.simulation_timer.timeout.connect(self.simulate_vehicle_data)
        self.simulation_timer.start(100)  # 100 ms

        app.exec()

    def all_connector(self):
        self.set_speedometer_range_sig.connect(self.dash_board.dash_board_design_widget.set_speedometer_range)
        self.accelerator_sig.connect(self.dash_board.dash_board_design_widget.set_accelerator_state)
        self.set_current_speed_signal.connect(self.dash_board.dash_board_design_widget.set_speed)
        self.set_speedometer_resetter_sig.connect(self.dash_board.dash_board_design_widget.set_speedometer_resetter_state)
        self.break_sig.connect(self.dash_board.dash_board_design_widget.set_break_state)
        self.horn_sig.connect(self.dash_board.dash_board_design_widget.set_horn_state)
        self.indicator_sig.connect(self.dash_board.dash_board_design_widget.indicator_triger)
        self.set_battery_remaining_power_sig.connect(self.dash_board.dash_board_design_widget.set_battery)
        self.charging_sig.connect(self.dash_board.dash_board_design_widget.set_charge_state)

    def set_dashboard_size(self, width, height):
        self.dashboard_height = height
        self.dashboard_width = width

    def hide_creator_button(self, hide):
        self.creator_btn_hide = hide

    def set_speedometer_range(self, top_speed):
        self.speedometer_topspeed = top_speed
        self.set_speedometer_range_sig.emit(top_speed)

    def apply_accelerator(self):
        self.keys_[Qt.Key.Key_W] = True
        self.accelerator_sig.emit(1)

    def release_accelerator(self):
        self.keys_[Qt.Key.Key_W] = False
        self.accelerator_sig.emit(0)

    def set_speed(self, current_speed):
        self.set_current_speed_signal.emit(current_speed)

    def set_speedometer_resetter_state(self, state):
        self.set_speedometer_resetter_sig.emit(state)

    def apply_break(self):
        self.keys_[Qt.Key.Key_Space] = True
        self.break_sig.emit(1)

    def release_break(self):
        """Freni deaktive etmek icin"""
        self.__dbc.release_break()
        # Gazebo'ya normal durma komutu gönder
        self.twist_msg.linear.x = 0.0
        self.cmd_vel_pub.publish(self.twist_msg)

    def sound_horn(self):
        """Kornayı etkinleştirmek için"""
        self.__dbc.sound_horn()

    def off_horn(self):
        """Kornayı kapamak için"""
        self.__dbc.off_horn()

    def left_indicator_on_or_off(self):
        """Sol gösterge yanıp söner"""
        self.__dbc.left_indicator_on_or_off()

    def right_indicator_on_or_off(self):
        """Sağ gösterge yanıp söner"""
        self.__dbc.right_indicator_on_or_off()

    def update_battery_power(self, current_battery_power):
        self.battery_level = current_battery_power
        self.set_battery_remaining_power_sig.emit(current_battery_power)

    def charging_on(self):
        self.charging_state = 1
        self.charging_sig.emit(1)

    def charging_off(self):
        self.charging_state = 0
        self.charging_sig.emit(0)

    def simulate_vehicle_data(self):
        # Hız için: Yaklaşık %1 ihtimalle yeni bir hedef hız belirleyelim
        if random.random() < 0.01:
            self.target_speed = random.randint(0, self.speedometer_topspeed)
            print("Yeni hedef hız:", self.target_speed)

        # Hız için ivme değerini azaltalım
        acceleration = 1
        if self.current_speed < self.target_speed:
            self.current_speed = min(self.current_speed + acceleration, self.target_speed)
        elif self.current_speed > self.target_speed:
            self.current_speed = max(self.current_speed - acceleration, self.target_speed)

        # Dashboarda ivmeli güncellenen hızı gönderiyoruz.
        self.dash_board.dash_board_design_widget.set_speed(self.current_speed)

        # Batarya seviyesini daha hızlı azalt
        if not self.charging_state:  # Şarj olmuyorsa azalt
            self.battery_level = max(0, self.battery_level - 0.1)
            self.dash_board.dash_board_design_widget.set_battery(self.battery_level)


class DashBoard(QWidget):
    """Bu, bu panoyu diğer pyqt widgetlerini yerleştirmek için bir pyqt widget sınıfıdır"""
    def __init__(self, parent=None):
        super(DashBoard, self).__init__(parent)
        
        self.vlayout = QVBoxLayout()
        self.setLayout(self.vlayout)

        class Dashboard(QMainWindow):
            def __init__(self):
                super().__init__()
                self.initUI()

    def show_dashboard(self):
        """Bu yöntem panoyu pencerenizde göstermek içindir"""
        global _dash_board
        
        self.dash_board_widget = _DashBoardMain(self, (self.width(), self.height()), True)
        self.dash_board_widget.move(0, 0)
        self.vlayout.addWidget(self.dash_board_widget)
        
        _dash_board = self.dash_board_widget


class TriggerAction():
    """Bu sınıf, gösterge panelinin tüm işlevsellik ayarlarını içerir \
       gösterge panelini ayrı bir pencere olarak göstermek için lunch_dashboard() yöntemi dahil"""
    def __init__(self):
        self.__dbc = _DashBoardControls()
        # ROS düğümünü başlat
        rospy.init_node('dashboard_node', anonymous=True)
        
        # ROS abonelikleri
        rospy.Subscriber('/odom', Odometry, self.odom_callback)
        rospy.Subscriber('/battery_state', BatteryState, self.battery_callback)
        rospy.Subscriber('/charging_state', Bool, self.charging_callback)
        
        # ROS yayıncıları
        self.cmd_vel_pub = rospy.Publisher('/cmd_vel', Twist, queue_size=10)
        
        # Twist mesajı oluştur
        self.twist_msg = Twist()

    def odom_callback(self, msg):
        """Odometry verilerinden hız bilgisini al"""
        # Lineer hızı al (m/s'den km/h'ye çevir)
        current_speed = abs(msg.twist.twist.linear.x * 3.6)
        self.set_speed(int(current_speed))

    def battery_callback(self, msg):
        """Batarya durumunu güncelle"""
        # Batarya yüzdesini al (0-100 arası)
        battery_percentage = int(msg.percentage * 100)
        self.update_battery_power(battery_percentage)

    def charging_callback(self, msg):
        """Şarj durumunu güncelle"""
        if msg.data:
            self.charging_on()
        else:
            self.charging_off()

    def apply_accelerator(self):
        """Hızlandırıcıyı etkinleştirmek için"""
        self.__dbc.apply_accelerator()
        # Gazebo'ya hız komutu gönder
        self.twist_msg.linear.x = 2.0  # m/s
        self.cmd_vel_pub.publish(self.twist_msg)

    def release_accelerator(self):
        """Hızlandırıcıyı devre dışı bırakmak için"""
        self.__dbc.release_accelerator()
        # Gazebo'ya dur komutu gönder
        self.twist_msg.linear.x = 0.0
        self.cmd_vel_pub.publish(self.twist_msg)

    def apply_break(self):
        """Freni aktive etmek icin"""
        self.__dbc.apply_break()
        # Gazebo'ya ani durma komutu gönder
        self.twist_msg.linear.x = 0.0
        self.cmd_vel_pub.publish(self.twist_msg)

    def launch_dashboard(self):
        """Gösterge paneli penceresini aç"""
        self.__dbc.launch_dashboard()

    def set_dashboard_size(self, width: int, height: int):
        """ Boyut, genişlik:yükseklik = 16:9'un en boy oranı olmalıdır
             not: bu yöntem, etkili olması için launch_dashboard() yöntemini çağırmadan önce çağrılmalıdır """
        if height is not None and width is not None:
            self.__dbc.set_dashboard_size(width, height)

    def hide_creator_button(self, hide: bool):
        """ Başlangıç ekranında yaratıcı düğmesini gizlemek için
             not: bu yöntem, etkili olması için launch_dashboard() yöntemini çağırmadan önce çağrılmalıdır"""
        self.__dbc.hide_creator_button(hide)

    def set_speedometer_range(self, top_speed: int):
        """Hız göstergesi aralığını (yani) 0'dan azami hıza ayarlayın
            Not: verilen değer 40 ile 400 arasında olmalı ve verilen değer dahili olarak 20'nin en yakın katına dönüştürülecektir"""
        self.__dbc.set_speedometer_range(top_speed)

    def set_speed(self, current_speed: int):
        """Hız, hız göstergesinde bulunan 0 ile en yüksek hız arasında olmalıdır.
            Hız göstergesi aralığını ayarlamak için set_speedometer_range() metodunu kullanın
            NOT: hız göstergeniz varsa, set_speedometer_resetter_state() metodunu çağırın ve 'True' değerini geçirin
            Bu set_speed() metodunu çağırdıktan sonra ve her hız göstergesi güncellendiğinde geçerli hız değerini geçirin """

        self.__dbc.set_speed(current_speed)

    def set_speedometer_resetter_state(self, state: bool):
        """Hızlandırıcı bırakıldıktan sonra hız göstergesinin dahili sıfırlama işlevini 0 kmph'ye açmak veya kapatmak için
            NOT: geçerli hızı güncellemek için hız göstergeniz yoksa durumu True olarak ayarlayın, aksi takdirde geçerli hızı güncellemek için hız göstergeniz varsa durumu False olarak ayarlayın"""
        self.__dbc.set_speedometer_resetter_state(state)

    def update_battery_power(self, current_battery_power: int):
        """Mevcut pil güç seviyesini yüzde olarak ayarlamak için
            NOT: Değer 0 ile 100 arasında olmalıdır"""
        self.__dbc.update_battery_power(current_battery_power)

    def charging_on(self):
        """Şarj işleminin açık olduğunu belirtmek için"""
        self.__dbc.charging_on()

    def charging_off(self):
        """Şarj işleminin kapalı olduğunu belirtmek için"""
        self.__dbc.charging_off()


# main
if __name__ == "__main__":
    try:
        ta = TriggerAction()
        ta.set_speedometer_range(10)  # Maksimum hızı 10 km/h olarak ayarla
        ta.launch_dashboard()
        
        # ROS döngüsünü başlat
        rospy.spin()
    except rospy.ROSInterruptException:
        pass
