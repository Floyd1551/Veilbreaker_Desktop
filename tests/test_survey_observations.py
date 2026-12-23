import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from veilbreaker.core import AppConfig
from veilbreaker.evidence import verify_bundle
from veilbreaker.survey import create_survey, export_session, read_session, set_lifecycle
from veilbreaker.survey_observations import add_observation, remove_observation, update_observation


class SurveyObservationTests(unittest.TestCase):
    def test_edit_retains_identity_time_history_and_export(self):
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder);created=create_survey(config,'DAS',[{'label':'Lobby'},{'label':'Hall'}]);path=created['survey_path']
            runs=[row['run_id'] for row in created['survey']['steps']]
            original={'run_id':runs[0],'category':'Obstruction','material':'Concrete','description':'Pillar','author':'Floyd'}
            first=add_observation(config,path,original)
            new=dict(original,run_id=runs[1],material='Reinforced concrete',description='Pillar beside door')
            updated=update_observation(config,path,first['id'],new,expected_revision=0)
            self.assertEqual(updated['id'],first['id'])
            self.assertEqual(updated['recorded_utc'],first['recorded_utc'])
            self.assertEqual(updated['source'],'operator')
            self.assertEqual(updated['revision'],1)
            self.assertEqual(updated['history'][0]['previous']['description'],'Pillar')
            self.assertEqual(updated['history'][0]['updated']['run_id'],runs[1])
            again=update_observation(config,path,first['id'],new,expected_revision=1)
            self.assertEqual(again['revision'],1)
            with self.assertRaisesRegex(ValueError,'changed'):
                update_observation(config,path,first['id'],original,expected_revision=0)
            with zipfile.ZipFile(export_session(config,path)) as bundle:
                row=json.loads(bundle.read('survey.json'))['observations'][0]
                self.assertEqual(row['history'][0]['previous']['material'],'Concrete')
                self.assertIn('Pillar beside door',bundle.read('survey_report.html').decode('utf-8'))

    def test_edit_rejects_removed_invalid_or_locked_observations(self):
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder);created=create_survey(config,'Survey',[{}]);path=created['survey_path']
            values={'run_id':None,'category':'Other','material':'Unknown','description':'Observed','author':''}
            row=add_observation(config,path,values)
            for change in ({'run_id':'not-a-point'}, {'description':' '}, {'material':'Unrecognized'}):
                with self.assertRaises(ValueError):update_observation(config,path,row['id'],dict(values,**change),expected_revision=0)
            set_lifecycle(config,path,True)
            with self.assertRaisesRegex(ValueError,'Reopen'):update_observation(config,path,row['id'],values,expected_revision=0)
            set_lifecycle(config,path,False)
            remove_observation(config,path,row['id'])
            with self.assertRaisesRegex(ValueError,'removed'):update_observation(config,path,row['id'],values,expected_revision=0)

    def test_edit_preserves_original_diagnostic_evidence_and_trash_guard(self):
        from veilbreaker import core
        from veilbreaker.library import trash_survey, restore_entry
        from veilbreaker.survey import execute_survey
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder)
            with patch.object(core.VeilbreakerApplication,'collect_passive',return_value=({'latency_ms':1},[])):
                made=execute_survey(config,'Walk',[{}],manual=True)
            path=made['survey_path'];step=made['survey']['steps'][0]
            set_lifecycle(config,path,False)
            evidence=Path(step['evidence_zip']);original=evidence.read_bytes()
            values={'run_id':step['run_id'],'category':'Other','material':'Unknown','description':'First','author':''}
            row=add_observation(config,path,values)
            update_observation(config,path,row['id'],dict(values,description='Corrected'),expected_revision=0)
            self.assertEqual(evidence.read_bytes(),original)
            entry=trash_survey(config,path)
            with self.assertRaisesRegex(ValueError,'Restore'):
                update_observation(config,path,row['id'],values,expected_revision=1)
            restore_entry(config,entry)
            self.assertEqual(read_session(config,path)['observations'][0]['description'],'Corrected')

    def test_stale_delete_does_not_remove_a_newer_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder);created=create_survey(config,'Survey',[{}]);path=created['survey_path']
            values={'run_id':None,'category':'Other','material':'Unknown','description':'First','author':''}
            row=add_observation(config,path,values)
            update_observation(config,path,row['id'],dict(values,description='Updated'),expected_revision=0)
            with self.assertRaisesRegex(ValueError,'changed'):
                remove_observation(config,path,row['id'],expected_revision=0)
            self.assertNotIn('deleted_utc',read_session(config,path)['observations'][0])

    def test_save_reopen_and_export_operator_observation(self):
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder)
            created=create_survey(config,'DAS walk',[{'label':'Lobby'}]);path=created['survey_path']
            run=created['survey']['steps'][0]['run_id']
            record=add_observation(config,path,{'run_id':run,'category':'Obstruction','material':'Reinforced concrete',
                'description':'Pillar <near> antenna','author':'Field engineer'})
            saved=read_session(config,path)['observations'][0]
            self.assertEqual(saved['id'],record['id'])
            self.assertEqual(saved['source'],'operator')
            self.assertEqual(saved['run_id'],run)
            self.assertNotIn('gps',saved)
            bundle=export_session(config,path)
            self.assertEqual(verify_bundle(bundle)['status'],'verified')
            with zipfile.ZipFile(bundle) as archive:
                html=archive.read('survey_report.html').decode('utf-8')
                self.assertIn('Pillar &lt;near&gt; antenna',html)
                self.assertIn('Operator observation',html)
                self.assertIn(record['id'],html)
                data=json.loads(archive.read('survey.json'))
                self.assertEqual(data['observations'][0]['id'],record['id'])
            remove_observation(config,path,record['id'])
            self.assertTrue(read_session(config,path)['observations'][0]['deleted_utc'])
            with zipfile.ZipFile(export_session(config,path)) as archive:
                self.assertNotIn('Pillar &lt;near&gt; antenna',archive.read('survey_report.html').decode('utf-8'))

    def test_trashed_survey_blocks_edits_and_restore_keeps_observation(self):
        from veilbreaker.library import trash_survey, restore_entry
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder);created=create_survey(config,'Walk',[{}]);path=created['survey_path']
            values={'run_id':None,'category':'Other','material':'Unknown','description':'Uncertain obstruction','author':''}
            record=add_observation(config,path,values)
            entry=trash_survey(config,path)
            with self.assertRaisesRegex(ValueError,'Restore'):
                add_observation(config,path,values)
            restore_entry(config,entry)
            self.assertEqual(read_session(config,path)['observations'][0]['id'],record['id'])

    def test_invalid_point_blank_description_and_completed_survey_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            config=AppConfig(data_dir=folder);created=create_survey(config,'Survey',[{}]);path=created['survey_path']
            valid={'run_id':None,'category':'Other','material':'Unknown','description':'Observed','author':''}
            for change in ({'run_id':'outside'}, {'description':'  '}, {'category':'invented'}, {'material':'invented'}):
                with self.assertRaises(ValueError):add_observation(config,path,dict(valid,**change))
            set_lifecycle(config,path,True)
            with self.assertRaisesRegex(ValueError,'Reopen'):
                add_observation(config,path,valid)


class ObservationDetailTests(unittest.TestCase):
    """Optional dimensions, thickness, orientation and moisture with known/estimated/unknown states."""

    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.config=AppConfig(data_dir=self.folder.name)
        self.path=create_survey(self.config,'Details',[{'label':'Lobby'}])['survey_path']
        self.values={'run_id':None,'category':'Obstruction','material':'Concrete','description':'Pillar','author':''}

    def test_details_default_to_unknown_and_are_never_required(self):
        from veilbreaker.survey_observations import DETAILS, observation_details
        row=add_observation(self.config,self.path,self.values)
        self.assertEqual(set(row['details']),{key for key,_label,_hint in DETAILS})
        self.assertTrue(all(entry=={'state':'unknown','value':''} for entry in row['details'].values()))
        self.assertEqual(observation_details({}),row['details'])

    def test_known_and_estimated_values_are_stored_with_their_state(self):
        details={'thickness':{'state':'estimated','value':' about 40 cm '},'moisture':{'state':'known','value':'Wet after rain'}}
        row=add_observation(self.config,self.path,dict(self.values,details=details))
        self.assertEqual(row['details']['thickness'],{'state':'estimated','value':'about 40 cm'})
        self.assertEqual(row['details']['moisture'],{'state':'known','value':'Wet after rain'})
        self.assertEqual(row['details']['dimensions'],{'state':'unknown','value':''})

    def test_invalid_details_are_rejected(self):
        for details in ({'thickness':{'state':'known','value':''}},
                        {'thickness':{'state':'measured','value':'1 m'}},
                        {'thickness':{'state':'unknown','value':'20 cm'}},
                        {'reinforcement':{'state':'known','value':'rebar'}},
                        {'thickness':{'state':'known','value':'x'*121}},
                        {'thickness':'20 cm'}, []):
            with self.subTest(details=details), self.assertRaises(ValueError):
                add_observation(self.config,self.path,dict(self.values,details=details))

    def test_older_records_without_details_edit_without_a_spurious_revision(self):
        from veilbreaker.survey import _session_path
        from veilbreaker.recovery import atomic_json
        row=add_observation(self.config,self.path,self.values)
        path=_session_path(self.config,self.path);session=read_session(self.config,self.path)
        del session['observations'][0]['details'];atomic_json(path,session)
        again=update_observation(self.config,self.path,row['id'],self.values,expected_revision=0)
        self.assertEqual(again.get('revision',0),0)
        changed=update_observation(self.config,self.path,row['id'],dict(self.values,details={'orientation':{'state':'estimated','value':'Faces the door'}}),expected_revision=0)
        self.assertEqual(changed['revision'],1)
        self.assertEqual(changed['history'][0]['previous']['details']['orientation']['state'],'unknown')
        self.assertEqual(changed['history'][0]['updated']['details']['orientation']['value'],'Faces the door')

    def test_summary_text_names_the_state(self):
        from veilbreaker.survey_observations import details_text
        self.assertEqual(details_text({}),'None recorded')
        row=add_observation(self.config,self.path,dict(self.values,details={'thickness':{'state':'estimated','value':'30 cm'},
                                                                              'moisture':{'state':'known','value':'Dry'}}))
        self.assertEqual(details_text(row),'Thickness: 30 cm (estimated); Moisture: Dry (known)')

    def test_report_and_csv_carry_details_and_unknowns(self):
        import csv, io
        add_observation(self.config,self.path,dict(self.values,details={'thickness':{'state':'estimated','value':'30 cm'}}))
        add_observation(self.config,self.path,dict(self.values,description='No details'))
        with zipfile.ZipFile(export_session(self.config,self.path)) as bundle:
            report=bundle.read('survey_report.html').decode('utf-8')
            self.assertIn('Thickness: 30 cm (estimated)',report)
            self.assertIn('None recorded',report)
            rows=list(csv.DictReader(io.StringIO(bundle.read('operator-observations.csv').decode('utf-8-sig'))))
        self.assertEqual((rows[0]['Thickness'],rows[0]['Thickness state']),('30 cm','estimated'))
        self.assertEqual((rows[1]['Thickness'],rows[1]['Thickness state']),('','unknown'))
        self.assertEqual(rows[0]['Moisture state'],'unknown')


if __name__ == '__main__': unittest.main()
