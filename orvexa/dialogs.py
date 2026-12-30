import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QGridLayout, QHBoxLayout, QSpinBox,
    QDoubleSpinBox, QCheckBox, QMessageBox, QWidget, QTextBrowser, QProgressBar, QScrollArea, QApplication, QFrame)
from .domain import Metrics
from .widgets import label, button, row, SpinBox, DoubleSpinBox, Card, CheckBox
from .theme import TEXT,MUTED,ACCENT,WARN

class MetricsDialog(QDialog):
    def __init__(self, metrics, parent=None):
        super().__init__(parent)
        self.setWindowTitle('ORVEXA · New Measurement')
        self.setMinimumWidth(560);self.resize(600,680)
        box=QVBoxLayout(self);box.setContentsMargins(24,22,24,20);box.setSpacing(12)
        box.addWidget(label('New Measurement',25,TEXT,True));box.addWidget(label('Enter your resting measurements manually.',14,MUTED));box.addWidget(label('Manual entry | No sensors connected | Timestamp recorded on save',12,MUTED,wrap=True))
        previous=bool(getattr(parent,'current_id',None));box.addWidget(label('Prefilled from your last readings. Confirm or replace them before saving.' if previous else 'Prefilled example values are not readings. Replace them with your actual measurements before saving.',13,WARN,wrap=True))
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);body=QWidget();form=QVBoxLayout(body);form.setContentsMargins(0,0,8,0);form.setSpacing(12);scroll.setWidget(body);box.addWidget(scroll,1)
        self.fields={}
        def field(key,title,minimum,maximum,decimals,suffix=''):
            part=QVBoxLayout();part.setSpacing(4);part.addWidget(label(title,13,MUTED,True))
            control=DoubleSpinBox() if decimals else SpinBox()
            if decimals:control.setDecimals(decimals);control.setSingleStep(.1)
            control.setRange(minimum,maximum);control.setValue(getattr(metrics,key));control.setSuffix(suffix);control.setMinimumHeight(46);control.setStyleSheet('font-size:17px;');control.setAccessibleName(title);self.fields[key]=control;part.addWidget(control);return part
        form.addWidget(label('Physiological measurements',19,TEXT,True));grid=QGridLayout();grid.setSpacing(12)
        for i,spec in enumerate([('heart','Heart Rate',30,220,0,' bpm'),('spo2','SpO\u2082',50,100,1,' %'),('temperature','Temperature',32,43,1,' \u00b0C')]):grid.addLayout(field(*spec),i//2,i%2)
        form.addLayout(grid);form.addWidget(label('Sleep & self-reported condition',19,TEXT,True))
        group=QGridLayout();group.setSpacing(12);sleep=QVBoxLayout();sleep.addWidget(label('Sleep duration',13,MUTED,True))
        self.sleep_hours=SpinBox();self.sleep_hours.setRange(0,16);self.sleep_hours.setSuffix(' h');self.sleep_hours.setAccessibleName('Sleep hours');self.sleep_minutes=SpinBox();self.sleep_minutes.setRange(0,59);self.sleep_minutes.setSuffix(' min');self.sleep_minutes.setAccessibleName('Sleep minutes');total=round(metrics.sleep_hours*60);self.sleep_hours.setValue(total//60);self.sleep_minutes.setValue(total%60);self.sleep_hours.valueChanged.connect(lambda hours:self.sleep_minutes.setMaximum(0 if hours==16 else 59));self.sleep_minutes.setMaximum(0 if total//60==16 else 59);self.sleep_hours.setMinimumHeight(46);self.sleep_minutes.setMinimumHeight(46);sleep.addLayout(row(self.sleep_hours,self.sleep_minutes,spacing=6));group.addLayout(sleep,0,0);group.addLayout(field('fatigue','Fatigue (0-10)',0,10,0,' / 10'),0,1);form.addLayout(group)
        self.symptoms=CheckBox('Pain, dizziness, or unusual discomfort is present');self.symptoms.setChecked(metrics.symptoms);form.addWidget(self.symptoms)
        self.symptom_note=label('Reported discomfort requires mission medical officer review before exercise.',13,WARN,wrap=True);self.symptom_note.setVisible(self.symptoms.isChecked());self.symptoms.toggled.connect(self.symptom_note.setVisible);form.addWidget(self.symptom_note)
        form.addWidget(label('Personal baseline',19,TEXT,True));form.addLayout(field('baseline_heart','Resting heart rate baseline (profile)',35,110,0,' bpm'));form.addWidget(label('This is your personal comparison value, not your current reading. Agree on actual exercise loads with the mission medical officer.',13,MUTED,wrap=True));form.addStretch()
        box.addWidget(label('Exercise loads require review by the mission medical officer.',12,WARN,wrap=True))
        self.confirm_prefill=CheckBox('I confirm these are my actual measurements.');box.addWidget(self.confirm_prefill)
        self.error=label('',13,'#FF8585',wrap=True);self.error.hide();box.addWidget(self.error)
        self.save_button=button('Save Measurements',self.confirm,primary=True);box.addLayout(row(None,button('Cancel',self.reject,secondary=True),self.save_button));self.save_callback=None;self.saved_id=None
        screen=QApplication.primaryScreen().availableGeometry();self.resize(min(600,screen.width()-20),min(700,screen.height()-30))

    def metrics(self):
        values={key:field.value() for key,field in self.fields.items()}
        values['sleep_hours']=self.sleep_hours.value()+self.sleep_minutes.value()/60
        values['symptoms']=self.symptoms.isChecked()
        return Metrics(**values).validate()

    def confirm(self):
        try:
            if not self.confirm_prefill.isChecked():raise ValueError('Confirm that the entered values are your actual measurements before saving.')
            for field in [*self.fields.values(),self.sleep_hours,self.sleep_minutes]:
                if not field.hasAcceptableInput():raise ValueError('Check the highlighted input: enter a valid number within its allowed range.')
            metrics=self.metrics()
            if self.save_callback is not None:self.saved_id=self.save_callback(metrics)
        except (ValueError,OSError) as exc:
            self.error.setText(str(exc));self.error.show();return
        self.accept()

class WorkoutDialog(QDialog):
    def __init__(self, plan, mode, parent=None):
        super().__init__(parent)
        self.setWindowTitle('ORVEXA · Workout')
        self.setMinimumWidth(620)
        self.setMaximumWidth(920)
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(820,screen.width()-30),min(720,screen.height()-30))
        self.plan=tuple(plan)
        if not self.plan:
            raise ValueError('There are no exercises in this workout.')
        self.mode=mode
        self.index=0
        self.completed=0
        self.elapsed=0.0
        self.step_elapsed=0.0
        self.running=False
        self.finished_session=False
        self.last_tick=None
        self.timer=QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.tick)
        self.finished.connect(self.stop_timer)
        self.box=QVBoxLayout(self)
        self.box.setContentsMargins(24,18,24,18)
        self.box.setSpacing(8)
        self.build_step()

    def clear(self):
        while self.box.count():
            item=self.box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                layout=item.layout()
                while layout.count():
                    child=layout.takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
                layout.deleteLater()

    def build_step(self):
        self.clear()
        exercise=self.plan[self.index]
        self.state=label('Ready',14,ACCENT,True)
        self.box.addLayout(row(label(f'{"AI-generated draft" if self.mode=="ai" else "Sample plan"} | Exercise {self.index+1} of {len(self.plan)}',14,MUTED,True),None,self.state))
        self.box.addWidget(label(exercise.name,30,TEXT,True,wrap=True));self.box.addWidget(label(f'{exercise.equipment} | {exercise.minutes} planned min',14,MUTED))
        sequence=QHBoxLayout();sequence.setSpacing(5)
        for i,e in enumerate(self.plan):
            state='Completed' if i<self.index else 'Current' if i==self.index else 'Upcoming'
            step=label(f'{i+1} {state}',12,TEXT if i==self.index else MUTED,True,wrap=True);step.setStyleSheet(step.styleSheet()+f'padding:6px;border-radius:6px;background:{"#294A56" if i==self.index else "#152235"};');step.setAccessibleName(f'{e.name}: {state}');sequence.addWidget(step,1)
        self.box.addLayout(sequence)
        self.clock=label('',88,TEXT,True);self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter);self.box.addWidget(self.clock)
        note=label('Time remaining in this exercise',14,MUTED);note.setAlignment(Qt.AlignmentFlag.AlignCenter);self.box.addWidget(note)
        self.progress=QProgressBar();self.progress.setRange(0,1000);self.progress.setTextVisible(False);self.progress.setFixedHeight(8);self.progress.setAccessibleName('Current exercise progress');self.box.addWidget(self.progress)
        self.elapsed_label=label('',14,MUTED);self.box.addWidget(self.elapsed_label)
        self.box.addWidget(label('Instructions',17,TEXT,True));instructions=QTextBrowser();instructions.setObjectName('Instructions');instructions.setPlainText(exercise.steps);instructions.setMinimumHeight(90);instructions.setMaximumHeight(160);instructions.setOpenExternalLinks(False);instructions.setStyleSheet('font-size:15px;');self.box.addWidget(instructions,1)
        safety=Card(padding=12);safety.setObjectName('Notice');safety.box.addWidget(label('Safety & specialist review',14,WARN,True));safety.box.addWidget(label('Stop if you experience pain, dizziness, or unusual shortness of breath. Exercise load and technique must be determined by a mission specialist.',13,WARN,wrap=True));self.box.addWidget(safety)
        self.toggle=button('Start',self.toggle_timer,icon='play',primary=True);self.toggle.setAutoDefault(False);self.toggle.setMinimumHeight(52)
        next_button=button('Complete and Finish' if self.index==len(self.plan)-1 else 'Complete and Next',self.next_step,icon='arrow');next_button.setAutoDefault(False);next_button.setMinimumHeight(52);self.box.addLayout(row(self.toggle,next_button))
        self.box.addWidget(label('Complete marks this exercise complete. Only actual tracked time is saved, even if you advance early.',13,MUTED,wrap=True));self.update_clock()

    def update_clock(self):
        left=max(0,self.plan[self.index].minutes*60-int(self.step_elapsed))
        self.clock.setText(f'{left//60:02d}:{left%60:02d}')
        self.progress.setValue(min(1000,int(1000*self.step_elapsed/(self.plan[self.index].minutes*60))))
        self.elapsed_label.setText(f'Session tracked: {int(self.elapsed)//60:02d}:{int(self.elapsed)%60:02d} | {self.completed} exercises completed')

    def tick(self):
        if not self.running:
            return
        now=time.monotonic()
        delta=max(0,now-self.last_tick)
        self.last_tick=now
        remaining=max(0,self.plan[self.index].minutes*60-self.step_elapsed)
        delta=min(delta,remaining)
        self.step_elapsed+=delta
        self.elapsed+=delta
        self.update_clock()
        if self.step_elapsed>=self.plan[self.index].minutes*60:
            self.pause()
            self.toggle.setText('Exercise Completed')
            self.state.setText('Exercise finished')
            self.toggle.setEnabled(False)

    def pause(self):
        self.running=False
        self.timer.stop()
        self.toggle.setText('Resume')
        self.state.setText('Paused')

    def toggle_timer(self):
        if self.finished_session or self.step_elapsed>=self.plan[self.index].minutes*60:
            return
        if self.running:
            self.tick()
            if self.running:
                self.pause()
        else:
            self.running=True
            self.last_tick=time.monotonic()
            self.timer.start()
            self.toggle.setText('Pause')
            self.state.setText('Running')

    def next_step(self):
        if self.finished_session:
            return
        if self.running:
            self.tick()
        self.pause()
        self.completed+=1
        if self.index+1<len(self.plan):
            self.index+=1
            self.step_elapsed=0
            self.build_step()
        else:
            self.finished_session=True
            self.accept()

    def stop_timer(self):
        self.running=False
        self.timer.stop()

    def reject(self):
        if self.running:
            self.tick()
        self.pause()
        if self.elapsed or self.completed:
            answer=QMessageBox.question(self,'End Workout?','Save the completed portion of this workout to the log?',
                QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save)
            if answer==QMessageBox.StandardButton.Cancel:
                return
            if answer==QMessageBox.StandardButton.Save:
                self.finished_session=True
                self.accept()
                return
        super().reject()
