"""Sequential site-survey sessions with independent evidence for every run."""
import csv
from dataclasses import asdict
from contextlib import contextmanager
import io
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import tempfile
import uuid
import zipfile

from . import core
from .evidence import write_manifest
from .recovery import atomic_json, process_alive

FLAGS = {"active", "guided", "cellular", "starlink", "sdr", "throughput", "wifi_scan", "path_trace", "band_survey", "ble_scan"}


def validate_steps(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 20:
        raise ValueError("A survey requires 1–20 test steps")
    clean = []
    for index, step in enumerate(steps, 1):
        if not isinstance(step, dict):
            raise ValueError("Each step must be an object")
        label = step.get("label", f"Test {index}")
        options = step.get("options", {})
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise ValueError("Test labels must contain 1–100 characters")
        if not isinstance(options, dict) or set(options) - FLAGS or any(type(v) is not bool for v in options.values()):
            raise ValueError("Test options must be supported boolean diagnostic flags")
        options = {flag: options.get(flag, False) for flag in sorted(FLAGS)}
        options["active"] = options["active"] or options["guided"]
        notes = step.get("notes", "")
        if not isinstance(notes, str) or len(notes) > 2000:
            raise ValueError("Point notes must be text up to 2000 characters")
        clean.append({"label": label.strip(), "options": options, "notes": notes})
    return clean


def create_survey(config, name, steps, manual=True):
    steps = validate_steps(steps)
    if not isinstance(name, str) or not name.strip() or len(name)>200:
        raise ValueError('Survey name must contain 1–200 characters')
    survey_id = 'survey-' + uuid.uuid4().hex[:12]
    path = config.root / 'surveys' / (survey_id + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    session = dict(schema_version=1, survey_id=survey_id, name=name.strip(), site_id=config.site_id,
        scenario=config.scenario, created_utc=core.utcnow_iso(), status='paused', lifecycle='open',
        manual=manual, pid=os.getpid(), sdr_settings=asdict(config.sdr), steps=[])
    for index, step in enumerate(steps, 1):
        session['steps'].append(dict(step, run_id=f'{survey_id}-{index:02d}',status='planned',settings=config.to_dict()))
    with session_lock(path):
        (path.parent/'settings').mkdir(exist_ok=True)
        atomic_json(path.parent/'settings'/path.name, config.to_dict())
        atomic_json(path,session)
    return dict(survey=read_session(config,path), survey_path=str(path))


def append_steps(config, path, steps):
    path=_session_path(config,path)
    added=validate_steps(steps)
    with session_lock(path):
        data=_editable_session(config,path)
        if data.get('lifecycle')=='completed': raise ValueError('Reopen the survey before adding tests')
        if len(data['steps'])+len(added)>20: raise ValueError('A survey can contain at most 20 tests')
        settings=config.to_dict()
        settings['site_id']=data['site_id']; settings['scenario']=data['scenario']
        for step in added:
            index=len(data['steps'])+1
            data['steps'].append(dict(step,run_id=f"{data['survey_id']}-{index:02d}",status='planned',settings=settings))
        data['status']='paused'
        data.setdefault('edit_history',[]).append(dict(timestamp=core.utcnow_iso(),action='add tests',count=len(added)))
        atomic_json(path,data)
    return read_session(config,path)


def attach_existing_runs(config, path, run_ids):
    """Link saved evidence without copying or re-running acquisition."""
    if not isinstance(run_ids, list) or not run_ids or any(not isinstance(r, str) for r in run_ids):
        raise ValueError('Select at least one saved diagnostic')
    if len(set(run_ids)) != len(run_ids):
        raise ValueError('A diagnostic can only appear once in a survey')
    path = _session_path(config, path)
    with session_lock(path):
        data = _editable_session(config, path)
        if data['lifecycle'] == 'completed':
            raise ValueError('Reopen the survey before adding diagnostics')
        if len(data['steps']) + len(run_ids) > 20:
            raise ValueError('A survey can contain at most 20 tests')
        if set(run_ids) & {s['run_id'] for s in data['steps']}:
            raise ValueError('A selected diagnostic is already in this survey')
        store = core.VeilbreakerStore(config.db_path)
        try:
            with store.db:
                store.db.execute('BEGIN IMMEDIATE')
                added = []
                for run_id in run_ids:
                    row = store.get_run(run_id)
                    if row is None:
                        raise ValueError('Diagnostic is missing or removed: ' + run_id)
                    artifact = Path(row['artifact_dir'] or config.artifacts_dir / run_id)
                    collection_path = artifact / 'collection.json'
                    status = 'complete'
                    if collection_path.is_file():
                        status = json.loads(collection_path.read_text(encoding='utf-8')).get('status', 'complete')
                    if status not in ('complete', 'partial', 'interrupted', 'failed'):
                        raise ValueError('Diagnostic has not finished: ' + run_id)
                    added.append(dict(label=(row['note'] or run_id)[:100], notes='', options={},
                        run_id=run_id, status=status, origin='linked',
                        source_site_id=row['site_id'], source_scenario=row['scenario']))
                data['steps'].extend(added)
                data.setdefault('edit_history', []).append(dict(timestamp=core.utcnow_iso(),
                    action='link existing diagnostics', run_ids=run_ids))
                atomic_json(path, data)
        finally:
            store.close()
    return read_session(config, path)


def set_lifecycle(config,path,completed):
    if type(completed) is not bool: raise ValueError('Invalid lifecycle')
    path=_session_path(config,path)
    with session_lock(path):
        data=_editable_session(config,path)
        data['lifecycle']='completed' if completed else 'open'
        if completed:
            for step in data['steps']:
                if step['status']=='planned': step['status']='not_run'
        data.setdefault('edit_history',[]).append(dict(timestamp=core.utcnow_iso(),action=data['lifecycle']))
        atomic_json(path,data)
    return read_session(config,path)


def update_survey(config,path,changes):
    if set(changes)-{'name','notes','manual','settings'}: raise ValueError('Unsupported survey attribute')
    path=_session_path(config,path)
    with session_lock(path):
        data=_editable_session(config,path)
        if data.get('lifecycle')=='completed': raise ValueError('Reopen before configuring the survey')
        if 'name' in changes and (not isinstance(changes['name'],str) or not changes['name'].strip() or len(changes['name'])>200): raise ValueError('Name must contain 1–200 characters')
        if 'notes' in changes and (not isinstance(changes['notes'],str) or len(changes['notes'])>2000): raise ValueError('Notes must contain at most 2000 characters')
        if 'manual' in changes and type(changes['manual']) is not bool: raise ValueError('Invalid manual progression option')
        previous={k:data.get(k) for k in changes if k!='settings'}
        if 'settings' in changes:
            settings=core.AppConfig.from_dict(changes['settings']).to_dict()
            settings['site_id']=data['site_id']; settings['scenario']=data['scenario']; settings['data_dir']=str(config.root)
            for step in data['steps']:
                if step['status'] in ('planned','not_run'): step['settings']=settings
        data.update({k:v for k,v in changes.items() if k!='settings'})
        data.setdefault('edit_history',[]).append(dict(timestamp=core.utcnow_iso(),action='configure',previous=previous))
        atomic_json(path,data)
    return read_session(config,path)


def execute_survey(config, name, steps, progress=None, manual=False):
    if type(manual) is not bool:
        raise ValueError("Manual progression must be a boolean")
    steps = validate_steps(steps)
    if not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise ValueError("Name the survey using 1–100 characters")
    if any(s["options"]["throughput"] for s in steps) and not config.iperf3_server:
        raise ValueError("Configure an iperf3 server before adding throughput tests")
    survey_id = "survey-" + uuid.uuid4().hex[:12]
    folder = config.root / "surveys"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{survey_id}.json"
    session = {"schema_version": 1, "survey_id": survey_id, "name": name.strip(), "site_id": config.site_id,
               "scenario": config.scenario, "created_utc": core.utcnow_iso(), "pid": os.getpid(),
               "status": "running", "manual": manual, "sdr_settings": asdict(config.sdr), "steps": []}
    for index, step in enumerate(steps, 1):
        session["steps"].append({**step, "run_id": f"{survey_id}-{index:02d}", "status": "planned"})
    with session_lock(path):
        (path.parent / "settings").mkdir(exist_ok=True)
        atomic_json(path.parent / "settings" / path.name, config.to_dict())
        atomic_json(path, session)
        return _run_session(config, path, session, progress)


@contextmanager
def session_lock(path):
    """OS-owned lock is released even if a survey worker is killed."""
    with Path(path).with_suffix(".lock").open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("This survey is already being modified by another worker") from exc
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def resume_survey(config, path, progress=None, *, android_live=None, expected_context=None, cancelled=None):
    if android_live is not None:
        from .survey_phone import validate_phone
        android_live = validate_phone(android_live)
        if not expected_context:
            raise ValueError('Select the next survey point before connecting the phone.')
    if cancelled and cancelled():
        raise ValueError('Survey phone capture cancelled before collection.')
    path = _session_path(config, path)
    with session_lock(path):
        session = _editable_session(config, path)
        if session.get("lifecycle") == "completed": raise ValueError("Reopen the survey before continuing")
        if not any(step["status"] in ("planned", "not_run") for step in session["steps"]):
            raise ValueError("No unrun tests remain. Completed, failed and interrupted tests are not repeated.")
        snapshot = path.parent / "settings" / path.name
        if not snapshot.exists():
            raise ValueError("This older session has no settings snapshot. Start a new survey to continue safely.")
        cfg = core.AppConfig.from_dict(json.loads(snapshot.read_text(encoding="utf-8")))
        cfg.data_dir = str(config.root)
        if android_live is not None:
            from .survey_flow import point_fingerprint
            step = next(s for s in session['steps'] if s['status'] in ('planned','not_run'))
            current = point_fingerprint(path, step, effective_step_config(cfg, step), session.get('manual', False))
            if current != expected_context:
                raise ValueError('Survey point or settings changed. Review the next point and reconnect the phone.')
        session["pid"] = os.getpid()
        session["status"] = "running"
        atomic_json(path, session)
        return _run_session(cfg, path, session, progress, android_live=android_live, cancelled=cancelled)


def _session_path(config, path):
    path = Path(path).resolve()
    if path.parent != (config.root / "surveys").resolve() or path.suffix != ".json" or path.name.endswith(".config.json"):
        raise ValueError("Choose a survey journal from this data directory")
    return path


def _editable_session(config, path):
    from .library import list_trash
    if any(r['kind']=='survey' and r['item_id']==Path(path).stem for r in list_trash(config)):
        raise ValueError('Restore this survey from Trash before editing')
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    observed = read_session(config, path)
    if observed["status"] == "running":
        raise ValueError("Wait for the current test to finish before changing this survey")
    for original, current in zip(raw["steps"], observed["steps"]):
        original["status"] = current["status"]
    raw["status"] = observed["status"]
    raw["lifecycle"] = observed["lifecycle"]
    return raw


def update_point_notes(config, path, index, notes):
    if not isinstance(notes, str) or len(notes) > 2000:
        raise ValueError("Point notes must be text up to 2000 characters")
    path = _session_path(config, path)
    with session_lock(path):
        session = _editable_session(config, path)
        if type(index) is not int or not 0 <= index < len(session["steps"]):
            raise ValueError("Select a survey point")
        step = session["steps"][index]
        step.setdefault("note_history", []).append({"timestamp": core.utcnow_iso(), "previous": step.get("notes", ""), "updated": notes})
        step["notes"] = notes
        atomic_json(path, session)
    return read_session(config, path)


def effective_step_config(config, step):
    """Use the same saved point settings for readiness and acquisition."""
    cfg = core.AppConfig.from_dict(step.get("settings", config.to_dict()))
    cfg.data_dir = str(config.root)
    cfg.cellular.enabled = step["options"]["cellular"]
    cfg.starlink.enabled = step["options"]["starlink"]
    cfg.sdr.enabled = step["options"]["sdr"]
    return cfg


def _run_session(config, path, session, progress, *, android_live=None, cancelled=None):
    for index, step in enumerate(session["steps"], 1):
        if step["status"] not in ("planned", "not_run"):
            continue
        step["status"] = "running"
        atomic_json(path, session)
        def notify(event):
            if progress:
                progress({**event, "source": f"Test {index}/{len(session['steps'])} · {step['label']} · {event['source']}"})
        notify({"event": "collection", "source": "starting", "status": "running"})
        cfg = effective_step_config(config, step)
        app = core.VeilbreakerApplication(cfg, progress=notify)
        try:
            transient = {}
            if android_live is not None:
                transient = dict(android_live=android_live, cancelled=cancelled)
                step['phone_capture'] = {k: android_live[k] for k in ('duration_s','cellular','location')}
            result = app.run(**step["options"], **transient, run_id=step["run_id"], note=f"{session['name']} / {step['label']} — {step.get('notes', '')}")
            step["status"] = result.collection.get("status", "complete")
        except Exception as exc:
            step["status"] = "failed"
            step["error"] = ('Phone point capture failed. Review retained evidence and reconnect before a new attempt.'
                             if android_live is not None else f"{type(exc).__name__}: {exc}")
        finally:
            app.close()
        atomic_json(path, session)
        if session.get("manual") or android_live is not None:
            break
    pending = any(s["status"] in ("planned", "not_run") for s in session["steps"])
    session["status"] = "paused" if pending else ("complete" if all(s["status"] == "complete" for s in session["steps"]) else "partial")
    if not pending:
        session["finished_utc"] = core.utcnow_iso()
    atomic_json(path, session)
    # The points are saved by now; a damaged attachment (photo, floor plan) stops only the export.
    try:
        bundle, warning = str(export_session(config, path)), None
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        bundle, warning = None, (f"The survey measurements were saved, but the survey export failed: {exc}. "
                                 "Fix or remove the attachment, then export the survey again.")
    result = {"survey": read_session(config, path), "survey_path": str(path), "evidence_zip": bundle}
    if warning:
        result["export_warning"] = warning
    return result


def read_session(config, path, *, include_trashed=True):
    session = json.loads(Path(path).read_text(encoding="utf-8"))
    if session.get("schema_version") != 1:
        raise ValueError("Unsupported survey format")
    session.setdefault("lifecycle", "completed" if session["status"] == "complete" else "open")
    stopped = session["status"] == "running" and not process_alive(int(session["pid"]))
    if stopped:
        session["status"] = "interrupted"
    store = core.VeilbreakerStore(config.db_path)
    try:
        if not include_trashed and store.db.execute(
            "SELECT 1 FROM trash_entries WHERE kind = 'survey' AND item_id = ?", (session['survey_id'],)
        ).fetchone():
            raise ValueError('Restore this survey from Trash before opening it.')
        for step in session["steps"]:
            row = store.get_run(step["run_id"])
            step["metrics"] = {}
            if row:
                step["metrics"] = json.loads(row["metrics_json"])
                step["assessment"] = json.loads(row["report_json"])["status"]
                collection_file = Path(row["artifact_dir"] or config.artifacts_dir / step["run_id"]) / "collection.json"
                if collection_file.exists():
                    step["status"] = json.loads(collection_file.read_text(encoding="utf-8"))["status"]
                step["evidence_zip"] = str(config.reports_dir / f"{step['run_id']}_evidence.zip")
            elif stopped and step["status"] == "running":
                step["status"] = "interrupted"
            elif stopped and step["status"] == "planned":
                step["status"] = "not_run"
    finally:
        store.close()
    values = {}
    for step in session["steps"]:
        for key, value in step["metrics"].items():
            if type(value) in (int, float) and math.isfinite(value):
                values.setdefault(key, []).append(value)
    session["numeric_summary"] = {key: {"observed": len(v), "minimum": min(v), "median": statistics.median(v), "maximum": max(v)}
                                  for key, v in sorted(values.items())}
    return session


def list_sessions(config):
    from .library import list_trash
    removed = {r['item_id'] for r in list_trash(config) if r['kind']=='survey'}
    sessions = []
    for path in sorted((config.root / "surveys").glob("survey-*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            session = read_session(config, path)
            if session["survey_id"] in removed: continue
            sessions.append((path, session))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sessions


def export_session(config, path, destination=None):
    from .survey_report import redact_metrics, report_value, wireless_context
    session = read_session(config, path)
    target = Path(destination) if destination else config.reports_dir / f"{session['survey_id']}_survey.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="veilbreaker-survey-") as temporary:
        folder = Path(temporary)
        keys = sorted({key for step in session["steps"] for key in step["metrics"]})
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["Test", "Point notes", "Run", "Collection", *[("'" + k if k.lstrip().startswith(("=", "+", "-", "@")) else k) for k in keys]])
        for step in session["steps"]:
            # JSON encoding keeps booleans/objects explicit and avoids interpreting metric strings as formulas.
            writer.writerow([json.dumps(step["label"], ensure_ascii=False), json.dumps(step.get("notes", ""), ensure_ascii=False), step["run_id"], step["status"],
                             *[json.dumps(report_value(k, step["metrics"][k]), ensure_ascii=False) if k in step["metrics"] else "" for k in keys]])
            evidence = Path(step["evidence_zip"]) if step.get("evidence_zip") else None
            if evidence and evidence.exists():
                from .shared_evidence import copy_for_export
                _, export_note = copy_for_export(evidence, folder)
                if export_note:
                    step["export_note"] = export_note
            elif evidence:
                step["export_note"] = "Original evidence ZIP is missing"
        (folder / "comparison.csv").write_text(stream.getvalue(), encoding="utf-8-sig")
        from .survey_observation_export import observations_csv
        observation_csv = observations_csv(session)
        if observation_csv is not None:
            with (folder / 'operator-observations.csv').open('w', encoding='utf-8-sig', newline='') as output:
                output.write(observation_csv)
        calculations=session.get('calculations',[])
        if isinstance(calculations,list):
            active=[row for row in calculations if isinstance(row,dict) and not row.get('deleted_utc')]
            if active:
                atomic_json(folder/'calculations.json',dict(format='veilbreaker.survey.calculations',version=1,calculations=active))
        from .survey_report import report_html
        from .survey_imagery import report_context
        from .cell_context import saved_context_html, load_context
        cell_html = saved_context_html(config,path)
        try: saved_cells = load_context(config,path)
        except (OSError,ValueError,KeyError,TypeError): saved_cells = None
        if saved_cells:
            shutil.copyfile(saved_cells["path"],folder/"cell-context.json")
            import base64
            for index, assessment in enumerate(saved_cells['context'].get('assessments',[]),1):
                encoded=assessment.get('profile_png')
                if encoded:(folder/f'terrain-profile-{index:03}.png').write_bytes(base64.b64decode(encoded,validate=True))
        imagery = report_context(config, path)
        from .survey_observation_photos import photo_context
        photos = photo_context(config, path, session, strict=True, export_dir=folder)
        from .survey_mobile_evidence import read_attached_mobile_surveys
        mobiles = read_attached_mobile_surveys(config, path, session)
        for mobile in mobiles:
            (folder / ('mobile-survey-' + mobile['sha256'] + '.json')).write_bytes(mobile['raw_bytes'])
        from .survey_walk_evidence import read_attached_walks
        walks = read_attached_walks(config, path, session)
        for walk in walks:
            (folder / ('mobile-walk-' + walk['sha256'] + '.json')).write_bytes(walk['raw_bytes'])
        from .survey_instrument_evidence import read_attached_captures
        instruments = read_attached_captures(config, path, session)
        for instrument in instruments:
            (folder / ('instrument-capture-' + instrument['sha256'] + '.json')).write_bytes(instrument['raw_bytes'])
        (folder / "survey_report.html").write_text(report_html(session, imagery, cell_html, photos, mobiles, instruments,
                                                                     *wireless_context(config, path, session)), encoding="utf-8")
        if imagery and imagery.get('image'):
            for source, destination_name in (('source.image','survey-map-source.image'),
                                              ('overlay.png','survey-map.png'),
                                              ('metadata.json','survey-map-metadata.json')):
                shutil.copyfile(imagery['asset_dir']/source, folder/destination_name)
        # Step metrics are the whole run metrics; Bluetooth names and addresses stay in the run evidence.
        atomic_json(folder / "survey.json", dict(session, steps=[dict(step, metrics=redact_metrics(step.get("metrics")))
                                                                for step in session["steps"]]))
        from .survey_spatial import export_spatial
        export_spatial(config, path, folder)
        (folder / "README.txt").write_text("Each step retains its original evidence. Where a run's evidence holds Bluetooth device names, this export carries a verified shared copy (*_evidence-shared.zip) with the names removed; its SHARED-COPY.txt and manifest record the original's SHA-256, and the complete original stays in Veilbreaker. Point notes, operator calculations and survey imagery are annotations and do not rewrite original run evidence. Calculations are estimates from operator-entered inputs, not measured evidence. Imagery source, bounds and preparation date accompany attached map assets. Missing values are blank, never zero. Compare equivalent tests and receiver settings; differing test flags or antenna placement can change results. Recovered/partial measurements remain explicitly labeled. When a damaged mobile source was recovered, the bundle includes an exact SHA-256-verified copy of its original bytes; the damaged copy was preserved locally during recovery. Recovery is disclosed in the report and is not a new measurement.\n", encoding="utf-8")
        write_manifest(folder, {"survey_id": session["survey_id"], "site_id": session["site_id"], "status": session["status"]})
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for item in folder.iterdir():
                archive.write(item, item.name)
    return target
