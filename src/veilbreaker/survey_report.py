"""Portable survey snapshots; no acquisition or changes to original evidence."""
from collections import Counter
from html import escape
import json
import math
import statistics
import base64
from .survey_observations import details_text


def text(value):
    if value is None:
        return 'Not observed'
    if isinstance(value, (dict, list, bool)):
        value = json.dumps(value, ensure_ascii=False)
    return escape(str(value)).replace('\n', '<br>')


def table(headers, rows):
    return '<table width="100%" cellspacing="0" cellpadding="7" border="1"><tr>' + ''.join(
        f'<th align="left">{text(h)}</th>' for h in headers) + '</tr>' + ''.join(
        '<tr>' + ''.join(f'<td>{text(v)}</td>' for v in row) + '</tr>' for row in rows) + '</table>'


def imagery_html(imagery):
    if not imagery:
        return ''
    parts = ['<h2>Survey area</h2>']
    if imagery.get('warning'):
        parts.append('<p><b>'+text(imagery['warning'])+'</b></p>')
    if imagery.get('image'):
        encoded = base64.b64encode(imagery['image']).decode('ascii')
        parts.append('<p><img width="960" src="data:image/png;base64,'+encoded+'" alt="Survey area with numbered measurement locations"></p>')
        parts.append(table(['Image type', 'Source', 'Imagery date', 'Prepared (UTC)'], [[
            imagery.get('imagery_type','reference').capitalize()+' imagery', imagery.get('source'),
            imagery.get('imagery_date') or 'Unknown (not the preparation date)', imagery.get('prepared_utc')]]))
        parts.append('<p>'+text(imagery.get('attribution'))+'</p>')
        parts.append('<p>Extent: '+text(imagery.get('bounds'))+' · '+text(imagery.get('crs'))+
                     '. '+str(len(imagery.get('points',[])))+' mapped points; '+text(imagery.get('missing_points',0))+' without qualified GPS.</p>')
        if imagery.get('manual_area'):
            parts.append('<p>Manually selected area; no receiver position is implied.</p>')
        if imagery.get('points'):
            parts.append(table(['Marker', 'Survey point', 'Run'], [[p.get('number'),p.get('label'),p.get('run_id')] for p in imagery['points']]))
        parts.append('<p>Historical geographic context; imagery does not establish current conditions, tower identity or line of sight.</p>')
    return '\n'.join(parts)


def observations_html(session, photos=None):
    raw=session.get('observations',[])
    if not isinstance(raw,list):
        return '<h2>Operator observations</h2><p>Observation data is unavailable.</p>'
    rows=[row for row in raw if isinstance(row,dict) and not row.get('deleted_utc')]
    if not rows:
        return ''
    labels={step.get('run_id'):step.get('label','Unnamed point') for step in session.get('steps',[])}
    result = ('<h2>Operator observations</h2><p>These are operator observations, not measured signal loss or proven propagation effects.</p>'+
        table(['Observation ID','Recorded UTC','Last edited UTC','Point','Type / material','Description','Details (operator stated)','Operator'],
              [[row.get('id'),row.get('recorded_utc'),row.get('updated_utc') or 'Not edited',labels.get(row.get('run_id'),'Survey-wide' if not row.get('run_id') else 'Point unavailable'),
                str(row.get('category','Unknown'))+' / '+str(row.get('material','Unknown')),
                row.get('description'),details_text(row),row.get('author') or 'Not supplied'] for row in rows])+
        '<p>Details are operator statements marked estimated or known; anything not stated is unknown. '
        'They describe the feature, not its radio loss.</p>')
    if photos is not None:
        for row in rows:
            if not row.get('photo'): continue
            image = photos.get(row.get('id'))
            result += '<h3>Operator photo · observation '+text(row.get('id'))+'</h3>'
            if image:
                result += '<p><img width="640" src="data:image/png;base64,'+base64.b64encode(image).decode('ascii')+'" alt="Operator photo"></p>'
            else:
                result += '<p>Photo unavailable or failed integrity validation.</p>'
    return result


def calculations_html(session):
    records=session.get('calculations',[])
    if not isinstance(records,list):
        return '<h2>Operator calculations</h2><p>Calculation records are unavailable.</p>'
    rows=[row for row in records if isinstance(row,dict) and not row.get('deleted_utc') and isinstance(row.get('snapshot'),dict)]
    if not rows:return ''
    labels={step.get('run_id'):step.get('label','Unnamed point') for step in session.get('steps',[])}
    parts=['<h2>Operator calculations</h2><p>Calculated estimates based on operator-entered inputs; these are not measured evidence.</p>']
    for row in rows:
        snap=row['snapshot'];run=row.get('run_id')
        parts.append('<h3>'+text(snap.get('title','Calculation'))+'</h3>')
        parts.append('<p>Calculated estimate · Calculator version: '+text(snap.get('version'))+' · Attached UTC: '+text(row.get('attached_utc'))+' · Point: '+text(labels.get(run,'Survey-wide' if not run else 'Point unavailable'))+' · ID: '+text(row.get('id'))+'</p>')
        parts.append('<p>Operator notes: '+text(row.get('notes') or 'None recorded')+'</p>')
        inputs=snap.get('inputs') if isinstance(snap.get('inputs'),dict) else {}
        names=snap.get('input_labels') if isinstance(snap.get('input_labels'),dict) else {}
        outputs=snap.get('outputs') if isinstance(snap.get('outputs'),dict) else {}
        parts.append(table(['Input','Entered value'],[[names.get(key,key),value] for key,value in inputs.items()]))
        parts.append(table(['Calculated result','Value'],[[key,value] for key,value in outputs.items()]))
        notes=snap.get('result_notes')
        for note in notes if isinstance(notes,list) else []:parts.append('<p>'+text(note)+'</p>')
        parts.append('<p>Method: '+text(snap.get('method'))+'<br>Assumptions and limitations: '+text(snap.get('limitations'))+'</p>')
        if isinstance(snap.get('source'),dict):
            source=snap['source'];parts.append('<p>Calculation input source: '+text(source.get('title'))+' · '+text(source.get('output'))+': '+text(source.get('value'))+'<br>Source inputs: '+text(source.get('inputs'))+'<br>Source method: '+text(source.get('method'))+'<br>Source limitations: '+text(source.get('limitations'))+'</p>')
    return '\n'.join(parts)


def mobile_sources_html(session, mobiles=None):
    sources = session.get('mobile_sources', [])
    if not sources:
        return ''
    result = ('<h2>Attached mobile survey evidence</h2>'
            '<p>Original mobile captures are retained separately from Desktop diagnostic runs. '
            'Point notes are operator observations. Location and cellular observations can have different timestamps.</p>' +
            table(['Source', 'Captures', 'Attached UTC', 'Original SHA-256'],
                  [[s.get('name'), s.get('point_count'), s.get('attached_utc'), s.get('sha256')] for s in sources]))
    for source in mobiles or []:
        result += '<h3>'+text(source['survey']['name'])+' · saved captures</h3>'
        recovery = source.get('recovery')
        if recovery:
            result += ('<p>Recovered verified copy · ' + text(recovery['restored_utc']) +
                       '. Its bytes match the original SHA-256. The damaged original was preserved locally during recovery; '
                       'the recovery is not a new measurement.</p>')
        result += table(['Capture', 'Captured UTC', 'Added on phone UTC', 'Operator note'],
            [[p['capture']['capture_id'], p['capture']['created_utc'], p['attached_utc'], p.get('operator_note') or 'None recorded']
             for p in source['survey']['points']])
    return result


def walk_sources_html(session):
    sources = session.get('walk_sources', [])
    if not sources: return ''
    return ('<h2>Attached mobile walk evidence</h2>'
            '<p>Original walk sessions are preserved separately from diagnostic runs. '
            'Phone location, cellular and Wi-Fi observations have independent timestamps; '
            'their positions are not verified and no heat map is inferred.</p>' +
            table(['Session ID', 'Status', 'Samples', 'Attached UTC', 'Original SHA-256'],
                  [[s.get('session_id'), s.get('status'), s.get('sample_count'), s.get('attached_utc'), s.get('sha256')] for s in sources]))


def _value(number, unit=''):
    return 'Not observed' if number is None else f'{number}{unit}'


def instrument_sources_html(session, captures=None):
    """Attached instrument captures. Summaries are shown when the validated captures are supplied."""
    sources = session.get('instrument_sources', [])
    if not sources:
        return ''
    parts = ['<h2>Attached instrument captures</h2>',
             '<p>Original captures are preserved byte for byte and re-validated on every read. Positions, speeds and '
             'zone states are sensor-reported; Veilbreaker only listened to the devices. Distances, angles, rates, '
             'dropouts and coincidences below are calculated from sensor-reported values. Mounting is operator-stated.</p>',
             table(['Capture ID', 'Models', 'Status', 'Frames', 'Survey point', 'Attached UTC', 'Original SHA-256'],
                   [[s.get('capture_id'), ', '.join(s.get('models') or []), s.get('status'), s.get('frame_count'),
                     s.get('run_id') or 'Whole survey', s.get('attached_utc'), s.get('sha256')] for s in sources])]
    for entry in captures or []:
        capture = entry['capture']
        rows = []
        for item in capture['devices']:
            instrument, summary = item['instrument'], item['summary']
            span = ('Not observed' if summary.get('angle_min_deg') is None
                    else f"{summary['angle_min_deg']}° to {summary['angle_max_deg']}°")
            rows.append([instrument['name'] or 'Unnamed', instrument['model_label'], instrument['mounting'] + ' (operator-stated)',
                         summary['frames'], summary['frames_per_s'], summary['rejected'],
                         f"{summary['dropouts']['count']} (longest {summary['dropouts']['longest_s']} s)",
                         _value(summary.get('nearest_m'), ' m'), _value(summary.get('farthest_m'), ' m'),
                         span if instrument['mounting'] == 'wall' else 'Not applicable (ceiling)'])
        parts.append(f"<h3>Capture {text(capture['capture_id'])} ({text(capture['status'])}, {text(capture['duration_s'])} s)</h3>")
        parts.append(table(['Device', 'Model', 'Mounting', 'Valid frames', 'Frames/s (calculated)', 'Rejected frames',
                            'Dropouts > 0.5 s (calculated)', 'Nearest (calculated)', 'Farthest (calculated)',
                            'Angle span (calculated)'], rows))
        for note in capture.get('notes') or []:
            parts.append(f'<p>{text(note)}</p>')
        comparison = capture.get('comparison')
        if comparison:
            parts.append(f"<p>{text(comparison['note'])} Coincident seconds: {text(comparison['coincident_count'])}. " +
                         text('; '.join(f'{pair}: {count}' for pair, count in comparison['pairs'].items())) + '.</p>')
    return ''.join(parts)


WIRELESS_KEYS = ('band_survey', 'ble_scan')
WIRELESS_SHOWN = 'Shown in the Wireless survey section'
CANDIDATE = 'candidate transmitter, not confirmed: Veilbreaker does not decode the station identification'


def report_value(key, value):
    """A point metric as reports and exports show it: wireless survey detail stays in its own section."""
    return WIRELESS_SHOWN if key in WIRELESS_KEYS and isinstance(value, dict) else value


def redact_metrics(metrics):
    """Run metrics as exports and comparisons carry them: device names and addresses stay in the run evidence."""
    return {key: report_value(key, value) for key, value in (metrics or {}).items()}


def wireless_context(config, path, session):
    """(points, reference) for the wireless section: placements from the survey's spatial sidecar."""
    from .noaa_reference import load_reference
    try:
        from .survey_spatial import load_spatial
        placements = load_spatial(config, path).get('placements', {})
    except (OSError, ValueError, KeyError, TypeError):
        placements = {}
    points = [{'label': s.get('label'), 'placement': placements.get(s.get('run_id')), 'metrics': s.get('metrics') or {}}
              for s in session.get('steps', [])]
    return points, load_reference(config.root)


def _noaa_cell(survey, placement, reference):
    from .noaa_reference import candidates
    record = next((p for p in survey.get('profiles') or [] if p.get('key') == 'noaa'), None)
    if not record:
        return 'Not surveyed'
    if record.get('status') != 'complete':
        return f"Not covered: {record.get('error') or 'profile did not complete'}"
    lines = []
    geographic = placement if isinstance(placement, dict) and placement.get('kind') == 'geographic' else None
    for entry in record.get('noaa') or []:
        if entry.get('state') not in ('Heard', 'Weak or intermittent'):
            continue
        lines.append(f"{entry['channel']} {entry['centre_mhz']:.3f} MHz: {entry['state']}")
        found = (candidates(reference, entry['centre_mhz'], geographic['latitude'], geographic['longitude'])
                 if geographic and reference else entry.get('candidates') or [])
        for c in found:
            lines.append(f"  {c['call_sign']} {c.get('site', '')}, {c['distance_km']:g} km ({CANDIDATE})")
    return '\n'.join(lines) or 'None heard in this capture'


def _busiest_cell(survey):
    lines = []
    for record in survey.get('profiles') or []:
        if record.get('key') == 'noaa' or record.get('band_level_only'):
            continue
        if record.get('status') != 'complete':
            lines.append(f"{record.get('title')}: not covered ({record.get('error') or 'did not complete'})")
            continue
        rows = [r for r in record.get('channels') or [] if r.get('busy_pct') is not None]
        if rows:
            top = max(rows, key=lambda r: r['busy_pct'])
            lines.append(f"{record.get('title')}: {top['name']} busy {top['busy_pct']:g}% of sweeps")
        else:
            lines.append(f"{record.get('title')}: not covered")
    return '\n'.join(lines) or 'Not surveyed'


def _land_mobile_cell(survey):
    record = next((p for p in survey.get('profiles') or [] if p.get('key') == 'land_mobile'), None)
    if not record:
        return 'Not surveyed'
    busy = (record.get('band_level') or {}).get('busy_pct')
    if record.get('status') != 'complete' or busy is None:
        return 'Not covered'
    return f'Land mobile (band level): {busy:g}% of the band busy (bins above the threshold, averaged over sweeps)'


def _bluetooth_cell(metrics):
    scan = metrics.get('ble_scan')
    if not isinstance(scan, dict):
        return 'Not available on this system' if metrics.get('ble_passive') is False else 'Not scanned'
    counts = ', '.join(f'{k} {n}' for k, n in sorted((scan.get('category_counts') or {}).items(), key=lambda i: (-i[1], i[0])))
    strongest = scan.get('strongest_rssi_dbm')
    return (f"About {scan.get('device_count', 0)} devices in {scan.get('scan_seconds')} s" + (f'; {counts}' if counts else '')
            + (f'; strongest {strongest} dBm (adapter-reported, uncalibrated)' if strongest is not None else ''))


def wireless_html(session, wireless=None, reference=None):
    """Per-point wireless survey summary. Never shows Bluetooth names or addresses."""
    points = wireless if wireless is not None else [
        {'label': s.get('label'), 'placement': None, 'metrics': s.get('metrics') or {}} for s in session.get('steps', [])]
    rows = []
    for point in points:
        metrics = point.get('metrics') or {}
        survey = metrics.get('band_survey') if isinstance(metrics.get('band_survey'), dict) else None
        if survey is None and not isinstance(metrics.get('ble_scan'), dict) and 'ble_passive' not in metrics:
            continue
        rows.append([point.get('label') or 'Point',
                     _noaa_cell(survey, point.get('placement'), reference) if survey else 'Not surveyed',
                     _busiest_cell(survey) if survey else 'Not surveyed',
                     _land_mobile_cell(survey) if survey else 'Not surveyed',
                     _bluetooth_cell(metrics)])
    if not rows:
        return ''
    # Surveys before 0.77 did not record the receiver; they are not assumed to be HackRF.
    names = sorted({(p.get('metrics') or {}).get('band_survey', {}).get('receiver') or ''
                    for p in points if isinstance((p.get('metrics') or {}).get('band_survey'), dict)})
    source = (f'an uncalibrated {escape(names[0])}' if len(names) == 1 and names[0]
              else 'an uncalibrated spectrum receiver' if len(names) <= 1 else 'uncalibrated spectrum receivers ('
              + escape(', '.join(n or 'not recorded' for n in names)) + ')')
    return ''.join([
        '<h2>Wireless survey</h2>',
        '<p>Band activity is energy only: busy % is calculated as the share of sweeps more than the threshold above the noise '
        f'floor, from {source} (levels are relative dB (uncalibrated)). Nothing was decoded. Land-mobile bands are '
        'shown as band-level numbers only. NOAA matches use the operator-imported transmitter list and the point\'s placement '
        '(or the run\'s GPS position) and are candidates only. Bluetooth counts come from a passive scan: they are a lower-bound '
        'estimate, categories are inferred, and no device names or addresses appear in this report.</p>',
        table(['Point', 'NOAA channels heard', 'Busiest channel per profile', 'Land mobile', 'Bluetooth'], rows)])


def report_html(session, imagery=None, cell_context="", photos=None, mobiles=None, instruments=None, wireless=None,
                reference=None):
    steps = session.get('steps', [])
    states = Counter(s.get('status', 'unknown') for s in steps)
    parts = ['<!doctype html><html><head><meta charset="utf-8"><title>Site survey report</title>',
             '<style>body{font-family:Arial,sans-serif;color:#172131;background:white;margin:28px;} '
             'h1,h2{color:#126759;} table{border-collapse:collapse;border-color:#ccd6df;} '
             'th{background:#e8f3f0;} td{vertical-align:top;} </style></head><body>',
             '<h1>Site survey report</h1>', f'<h2>{text(session.get("name", "Survey"))}</h2>',
             table(['Site', 'Scenario', 'Created (UTC)', 'Survey ID', 'Session state'], [[session.get(k, 'Unknown') for k in ('site_id', 'scenario', 'created_utc', 'survey_id', 'status')]]),
             '<p>Operator lifecycle: ' + text(session.get('lifecycle', 'completed' if session.get('status')=='complete' else 'open')) + '. ' + text(session.get('notes','')) + '</p>',
             imagery_html(imagery), cell_context, observations_html(session, photos), calculations_html(session), mobile_sources_html(session, mobiles), walk_sources_html(session), instrument_sources_html(session, instruments), wireless_html(session, wireless, reference),
             '<h2>Collection overview</h2>',
             f'<p>{states.get("complete", 0)} / {len(steps)} tests complete. ' + text(', '.join(f'{n} {s}' for s, n in sorted(states.items()))) + '.</p>',
             '<p>Collection completion is separate from service health. Missing measurements remain unknown. '
             'This report is a snapshot; save point notes before generating it.</p>',
             table(['Point', 'Collection', 'Assessment', 'Run'], [[s.get('label'), s.get('status'), s.get('assessment', 'Not assessed'), s.get('run_id', 'Unavailable')] for s in steps]),
             '<h2>Numeric measurement summary</h2>',
             '<p>Finite numeric measurements from complete tests only. Observed counts are relative to all planned points. '
             'These descriptive statistics do not establish comparability or improvement. Compare equivalent selections, '
             'receiver settings, antennas and conditions. RF power remains relative and uncalibrated.</p>']
    values = {}
    for step in steps:
        if step.get('status') == 'complete':
            for key, value in step.get('metrics', {}).items():
                if type(value) in (int, float) and math.isfinite(value):
                    values.setdefault(key, []).append(value)
    if values:
        parts.append(table(['Metric (native key / units)', 'Observed / planned', 'Minimum', 'Median', 'Maximum'],
                           [[k, f'{len(v)} / {len(steps)}', min(v), statistics.median(v), max(v)] for k, v in sorted(values.items())]))
    else:
        parts.append('<p>No numeric measurements from complete tests.</p>')
    keys = sorted({k for s in steps for k in s.get('metrics', {})})
    parts.append('<h2>Point details and measurement gaps</h2>')
    for index, step in enumerate(steps, 1):
        parts.extend([f'<h3>{index}. {text(step.get("label", "Point"))}</h3>',
                      f'<p>Collection: {text(step.get("status", "unknown"))} · Assessment: {text(step.get("assessment", "Not assessed"))}</p>',
                      '<p>Requested tests: ' + text(', '.join(k for k, v in sorted(step.get('options', {}).items()) if v) or 'Passive host/network') + '</p>',
                      '<p>Operator notes: ' + text(step.get('notes') or 'None recorded') + '</p>'])
        for key in ('error', 'export_note'):
            if step.get(key):
                parts.append(f'<p>{text(step[key])}</p>')
        if step.get('status') != 'complete':
            parts.append('<p>Incomplete test: available values below are retained but excluded from the numeric summary.</p>')
        parts.append(table(['Metric', 'Observed value'], [[k, report_value(k, step.get('metrics', {}).get(k))] for k in keys]) if keys else '<p>No measurements available.</p>')
    parts.append('<p>Original run evidence remains separate. Viewing this report does not verify evidence integrity. '
                 'Use the survey evidence ZIP for original bundles and the integrity manifest.</p></body></html>')
    from .legal import finish_html
    return finish_html('\n'.join(parts))
