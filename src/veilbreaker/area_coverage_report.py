"""Portable report for an offline area readiness preview."""
from .core import utcnow_iso
from .survey_report import table, text


def report_html(model):
    """Render saved preview results without promoting extents to field coverage."""
    parts=['<!doctype html><html><head><meta charset="utf-8"><title>Area readiness preview</title>',
           '<style>body{font:15px Arial,sans-serif;margin:28px;color:#172131}h1,h2{color:#126759}'
           'table{border-collapse:collapse;border-color:#ccd6df}th{background:#e8f3f0}td{vertical-align:top}</style>',
           '</head><body><h1>Area readiness preview</h1>',
           '<p>Checked (UTC): '+text(model.get('checked_utc') or 'Not recorded')+'<br>Report saved (UTC): '+text(utcnow_iso())+'<br>WGS84 bounds (west, south, east, north): '+text(model['bounds'])+'</p>',
           '<p>This is an offline snapshot of data availability and sparse checks. It is not a radio coverage prediction or a line-of-sight assessment.</p>']
    for key,title in (('map','Maps'),('terrain','Terrain'),('cell','Cell references'),('structures','Physical structures')):
        row=model[key]
        parts.append('<h2>'+title+'</h2><p><b>'+text(row['status'])+'</b><br>'+text(row['note'])+'</p>')
        if key=='cell':
            check=model.get('cell_integrity')
            if check is None:
                parts.append('<p>Cell database integrity: not checked. Reference counts are unverified.</p>')
            else:
                parts.append('<h3>Cell database integrity</h3><p>Status: '+text(check.get('status'))+
                    '<br>Checked dataset ID: '+text(check.get('dataset_id') or 'Unavailable')+
                    '<br>Checked (UTC): '+text(check.get('checked_utc'))+'<br>'+text(check.get('detail'))+
                    '<br>Derived database SHA-256, expected: '+text(check.get('expected_sha256') or 'Unavailable')+
                    '<br>Derived database SHA-256, actual: '+text(check.get('actual_sha256') or 'Unavailable')+
                    '<br>This is a point-in-time database check; files may change afterwards. The count query and checksum are separate operations.'+
                    '<br>Count query: '+text('same stable active database' if check.get('counts_status') == 'stable' else 'unverified; verification not applicable to preview counts')+'</p>')
            if row.get('source'):
                parts.append('<p>Source: '+text(row['source'])+' · Date: '+text(row.get('date'))+'<br>'+text(row.get('attribution'))+
                             '<br>Queried dataset ID: '+text(row.get('dataset_id') or 'Unavailable')+
                             '<br>Source file SHA-256: '+text(row.get('sha256'))+'</p>')
            if row.get('groups'):
                parts.append(table(['Radio','MCC','MNC','Records'],[[r.get(k) for k in ('radio','mcc','mnc','count')] for r in row['groups']]))
            elif row.get('source') and row.get('count') is None:
                parts.append('<p>Records: withheld / unavailable.</p>')
        else:
            packs=row.get('packs') or []
            if packs:
                parts.append(table(['Name','Source','Source date','Bounds','License / terms','Attribution / SHA-256'],
                    [[p.get('name'),p.get('source','Map catalog'),p.get('source_date'),
                      p.get('bounds_wgs84',p.get('bounds')),p.get('license'),p.get('attribution',p.get('sha256'))] for p in packs]))
            if key=='map' and model.get('map_inspection') is not None:
                inspection=model['map_inspection']
                parts.append('<h3>Map archive inspection</h3><p>Headers were inspected at check time. Checksums may be not checked or unavailable. '
                             'These checks are not coverage, complete tile, or authenticity guarantees; files may change afterwards. '
                             'A local-looking path may be a mapped network drive, so offline availability is not guaranteed.<br>Checked (UTC): '
                             +text(inspection.get('checked_utc'))+'<br>Inspection: '+text('complete' if inspection.get('complete') else 'incomplete')+'</p>')
                if inspection.get('entries'):
                    parts.append(table(['Map','Header','Checksum','Checksum source','Expected SHA-256','Actual SHA-256'], [[
                        p.get('name'),p.get('header_status'),p.get('checksum_status'),p.get('checksum_source'),
                        p.get('expected_sha256'),p.get('actual_sha256')] for p in inspection['entries']]))
                if inspection.get('rejected'):
                    parts.append(table(['Excluded map','Status','Detail'], [[p.get('name'),p.get('status'),p.get('detail')]
                                                                            for p in inspection['rejected']]))
                for warning in inspection.get('warnings', []):parts.append('<p>'+text(warning)+'</p>')
            if key=='terrain':
                if row.get('gaps'):
                    parts.append('<p>Extent gap count: '+text(row.get('gap_count',len(row['gaps'])))+'<br>Example extent gaps (west, south, east, north): '+text(row['gaps'][:10])+'</p>')
                sample=row.get('sample')
                if not sample:
                    parts.append('<p>No terrain sampling requested.</p>')
                elif sample['status']=='sampled':
                    parts.append('<p>'+text(sample['note'])+'</p>')
                    parts.append(table(['Grid','Total samples','Valid','Missing','Outside raster','No-data','Datum','Units','Declarations compatible'],
                        [[f"{sample['grid_size']} × {sample['grid_size']}",sample['total'],sample['valid'],sample['missing'],sample['outside'],
                          sample['nodata'],sample['datums'],sample['units'],sample['compatible']]]))
                    if sample.get('examples'):
                        parts.append('<p>Example missing coordinates (longitude, latitude): '+text(sample['examples'])+'</p>')
                elif sample['status']=='scanned':
                    parts.append('<p>'+text(sample['note'])+'</p>')
                    parts.append(table(['Pixels read','Valid','No-data','Filled by overlap','Not cross-checked','Packs','Datum','Units','Declarations compatible'],
                        [[sample['pixels'],sample['valid'],sample['nodata'],sample['filled_by_overlap'],sample['unchecked'],
                          sample['pack_count'],sample['datums'],sample['units'],sample['compatible']]]))
                    if sample.get('examples'):
                        parts.append('<p>Example no-data coordinates (longitude, latitude): '+text(sample['examples'])+'</p>')
                elif sample['status']=='skipped_integrity':
                    parts.append('<p>'+text(sample.get('note','Terrain sampling skipped because pack integrity was not verified.'))+'</p>')
                else:
                    parts.append('<p>No overlapping available terrain packs were sampled.</p>')
    integrity=model.get('integrity')
    if integrity is not None:
        packs=integrity.get('packs',[])
        parts.append('<h2>Regional pack integrity</h2><p>SHA-256 checks file integrity at the time checked; it is not coverage, accuracy, or absence of terrain gaps. Files may change afterwards; any terrain sample is a separate check.<br>Checked (UTC): '+text(integrity.get('checked_utc'))+
                     '<br>Verification: '+text('complete' if integrity.get('complete') else 'incomplete')+
                     '; intersecting packs identified: '+text(integrity.get('total_intersecting'))+'</p>')
        if packs:
            parts.append(table(['Name / pack ID','Kind','Status / detail','Source / date','License / terms','SHA-256','Bounds / coverage note'],
                [[str(p.get('name','Unknown'))+' · '+str(p.get('pack_id','Unknown')),p.get('kind'),str(p.get('status','Unknown'))+' · '+str(p.get('detail','')),
                  str(p.get('source','Unknown'))+' · '+str(p.get('source_date','Unknown')),p.get('license'),p.get('sha256'),
                  str(p.get('bounds_wgs84'))+' · '+str(p.get('coverage_note',''))] for p in packs]))
        else:
            parts.append('<p>No intersecting packs were verified.</p>')
        for warning in integrity.get('warnings',[]):parts.append('<p>'+text(warning)+'</p>')
    parts.append('</body></html>')
    from .legal import finish_html
    return finish_html('\n'.join(parts))
