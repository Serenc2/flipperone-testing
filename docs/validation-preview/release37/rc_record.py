"""Check RC setup completeness and evidence references. Does not operate the DUT."""
import argparse
import json
from pathlib import Path

FIELDS = ('board_revision','source_build','candidate_build','boot_profile','recovery_procedure',
          'restore_between_scenarios','display_model','cable','display_port','expected_mode',
          'audio_path','media_file','reference_data','usb_mode','wifi_fixture','flipctl_app')
CHECKS = {
    '28':'Cold boot and normal restart return control in the selected profile.',
    '29':'Buttons and touchpad operate FlipCTL, launch the selected app and return control.',
    '30':'After switching to battery and shutting down normally, reference data survives boot.',
    '31':'Verify the reference file over Wi-Fi before and after reconnect and via USB.',
    '34':'Use the shipped updater, verify versions, profile and persistent state, record the failure case.',
    '35':'Record display mode before boot, after boot and after reconnect, including audio if scoped.',
    '36':'Check video and audio, pause, seek, resume, stop and return to the interface.',
}
ROOT='https://github.com/flipperdevices/flipperone-testing/issues/'


def template():
    return {'setup':dict.fromkeys(FIELDS,''),
            'scenarios':{i:dict(issue=ROOT+i, objective=goal, verdict='not run',
                                evidence='', reason='', user_impact='', related_issue='')
                         for i,goal in CHECKS.items()}}


def present(value):
    return (isinstance(value,str) and value.strip().lower() not in
            ('','unknown','none','n/a','tbd','todo','pending','-') and '{{' not in value)


def validate(data):
    errors=[]
    if not isinstance(data,dict) or not isinstance(data.get('setup'),dict) or not isinstance(data.get('scenarios'),dict):
        return ['Expected setup and scenarios objects']
    cfg=data['setup']
    for field in FIELDS:
        if not present(cfg.get(field)):
            errors.append('Missing setup.'+field)
    if present(cfg.get('source_build')) and cfg['source_build']==cfg.get('candidate_build'):
        errors.append('Source and target builds must differ for the update scenario')
    for i in CHECKS:
        case=data['scenarios'].get(i)
        if not isinstance(case,dict) or case.get('issue')!=ROOT+i:
            errors.append('Missing or incorrect issue #'+i)
            continue
        # Omitted target fields inherit setup. Explicit observations must agree.
        for field in ('candidate_build', 'board_revision'):
            if field in case and case[field] != cfg.get(field):
                errors.append(f'Mismatched {field} #{i}')
        if i == '30' and 'reference_data' in case and case['reference_data'] != cfg.get('reference_data'):
            errors.append('Mismatched reference_data #30')
        verdict=case.get('verdict')
        if verdict not in ('pass','fail','blocked','not run'):
            errors.append('Unrecognized verdict #'+i)
            continue
        if verdict in ('pass','fail'):
            evidence = case.get('evidence')
            if not present(evidence) or evidence.strip().casefold() == 'ok':
                errors.append('Evidence required #'+i)
        if verdict in ('blocked','not run') and not present(case.get('reason')):
            errors.append('Missing reason #'+i)
        if verdict!='pass' and not present(case.get('user_impact')):
            errors.append('Missing user impact #'+i)
    return errors


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record',type=Path)
    args=parser.parse_args()
    errors=validate(json.loads(args.record.read_text(encoding='utf-8-sig')))
    if errors:
        print('\n'.join(errors))
        raise SystemExit(1)
    print('Record complete. Evidence contents and release decision require human review.')
