"""Behavioral checks for the native desktop redesign using isolated data."""
import os
import tempfile
import unittest
from datetime import datetime
from dataclasses import replace
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from orvexa.domain import Metrics, sample_plan, validate_ai_analysis
from orvexa.dialogs import WorkoutDialog,MetricsDialog
from orvexa.storage import Repository
from orvexa.ui import MainWindow
from orvexa.widgets import HealthChart

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
app=QApplication.instance() or QApplication([])

class RedesignTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.window=MainWindow(Repository(self.tmp.name))
        self.window.show()
        app.processEvents()

    def tearDown(self):
        self.window.close()
        app.processEvents()
        self.tmp.cleanup()

    def test_sample_source_changes_to_actual_record(self):
        self.assertIn('No saved measurements', self.window.measurement_source())
        self.assertEqual(self.window.source_badge.text(),'NO SAVED MEASUREMENTS')
        self.assertEqual(self.window.chart_widget.findChild(HealthChart).samples,[])
        self.window.current_id=self.window.repo.add_measurement(Metrics())
        self.window.measurements=self.window.repo.measurements()
        self.window.show_view('overview')
        self.assertIn('Last saved:',self.window.measurement_source())
        self.assertEqual(self.window.source_badge.text(),'SAVED MEASUREMENTS')
        chart=self.window.chart_widget.findChild(HealthChart)
        self.assertEqual(len(chart.samples),1)
        self.assertFalse(chart.demo)

    def test_metric_grid_reflows_and_keyboard_card_selects_metric(self):
        self.window.resize(1390,940)
        app.processEvents()
        self.assertEqual(self.window.metric_columns,4)
        self.window.resize(1060,730)
        app.processEvents()
        self.assertEqual(self.window.metric_columns,2)
        card=self.window.metric_widgets[1]
        card.setFocus()
        QTest.keyClick(card,Qt.Key.Key_Return)
        self.assertEqual(self.window.view,'health')
        self.assertEqual(self.window.chart_key,'spo2')
        self.assertEqual(self.window.metric_columns,2)

    def test_chart_points_are_observed_values_and_timestamps(self):
        stamps=[1700000000,1700000300,1700001200]
        chart=HealthChart([60,72,65],[],61,'bpm',False,timestamps=stamps)
        point=chart.point_text(1)
        self.assertIn('Saved measurement',point)
        self.assertIn('72 bpm',point)
        self.assertIn(datetime.fromtimestamp(stamps[1]).strftime('%d %b %Y, %H:%M'),point)
        QTest.keyClick(chart,Qt.Key.Key_Right)
        self.assertEqual(chart.selected,0)
        QTest.keyClick(chart,Qt.Key.Key_Right)
        self.assertEqual(chart.selected,1)
        chart.close()

    def test_guardrail_label_matches_displayed_analysis(self):
        from tests.test_core import PLAN
        self.window.analysis=validate_ai_analysis(PLAN)
        self.window.metrics=replace(Metrics(),symptoms=True)
        self.window.show_view('overview')
        texts=[field.text() for field in self.window.ai_widget.findChildren(QLabel)]
        self.assertIn('Local safety review',texts)
        self.assertNotIn('AI-generated',texts)

    def test_blank_key_and_empty_measurements_cannot_send(self):
        from orvexa.ai import AIConfig
        from unittest.mock import patch
        self.window.config=AIConfig(api_key='')
        self.assertFalse(self.window.configured())
        self.window.config=AIConfig(api_key='test')
        with patch('orvexa.ai.AIClient.analyze') as analyze:
            self.window.analyze();analyze.assert_not_called()
        self.window.show_view('assistant');self.assertFalse(self.window.send_button.isEnabled())

    def test_measurement_requires_confirmation_and_preserves_failed_write(self):
        dialog=MetricsDialog(Metrics(),self.window);dialog.show();dialog.confirm()
        self.assertTrue(dialog.error.isVisible());self.assertIsNone(dialog.saved_id)
        dialog.confirm_prefill.setChecked(True);dialog.fields['heart'].setValue(73)
        def fail(_):raise OSError('Disk full')
        dialog.save_callback=fail;dialog.confirm();self.assertTrue(dialog.isVisible());self.assertEqual(dialog.fields['heart'].value(),73)
        dialog.save_callback=self.window.repo.add_measurement;dialog.confirm();self.assertIsNotNone(dialog.saved_id);self.assertEqual(self.window.repo.counts()[0],1)

    def test_multiline_draft_and_workout_report(self):
        from PySide6.QtWidgets import QTableWidget
        self.window.show_view('assistant');self.window.chat_input.setText('First line')
        self.window.chat_input.moveCursor(self.window.chat_input.textCursor().MoveOperation.End)
        QTest.keyClick(self.window.chat_input,Qt.Key.Key_Return,Qt.KeyboardModifier.ShiftModifier)
        self.window.chat_input.insertPlainText('Second line')
        self.assertIn('First line\nSecond line',self.window.chat_draft)
        self.window.repo.add_session(60,1,sample_plan(Metrics()),'sample')
        self.window.show_view('reports');self.window.report_switch('workouts')
        table=self.window.scroll.widget().findChild(QTableWidget)
        self.assertEqual(table.rowCount(),1);self.assertEqual(table.item(0,2).text(),'1.0 min')

    def test_workout_progress_is_actual_elapsed_fraction(self):
        dialog=WorkoutDialog(sample_plan(Metrics()),'sample',self.window)
        self.assertEqual(dialog.progress.value(),0)
        dialog.step_elapsed=dialog.plan[0].minutes*30
        dialog.update_clock()
        self.assertEqual(dialog.progress.value(),500)
        dialog.next_step()
        self.assertEqual(dialog.progress.value(),0)
        dialog.close()
