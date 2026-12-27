"""Check recorded DisplayPort and Media Box evidence alongside an RC record."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

PHASES = ('before_boot', 'after_boot', 'reconnect')
ACTIONS = ('video', 'audio', 'pause', 'seek', 'resume', 'stop', 'return_to_ui')
RUN = ('pass', 'fail')
UNKNOWN = {'', '-', 'n/a', 'tbd', 'unknown', 'todo', 'pending', 'none'}


def present(x):
    return isinstance(x, str) and x.strip().lower() not in UNKNOWN and '{{' not in x


def timestamp(x):
    if present(x):
        try:
            t = datetime.fromisoformat(x)
            # fromisoformat normalizes overflowing offset minutes and seconds.
            # Check those components without narrowing the supported date forms.
            offset = re.search(r'[+-][0-9]{2}:?([0-9]{2})(?::?([0-9]{2}))?(?:[.,][0-9]+)?\Z', x)
            if offset and any(int(part) >= 60 for part in offset.groups('00')):
                return None
            if t.tzinfo is not None:
                return t
        except ValueError:
            pass
    return None


def validate(record, observations):
    errors = []

    def require(condition, description):
        if not condition:
            errors.append(description)

    def obj(value, field):
        if isinstance(value, dict):
            return value
        errors.append('Missing object ' + field)
        return {}

    def boolean(data, name, label):
        value = data.get(name)
        require(type(value) is bool, label + '.' + name + ' must be true or false')
        return value is True

    record = obj(record, 'record')
    setup = obj(record.get('setup'), 'setup')
    cases = obj(record.get('scenarios'), 'scenarios')
    observations = obj(observations, 'observations')
    verdicts = {}
    for n in ('35', '36'):
        case = obj(cases.get(n), n)
        verdict = case.get('verdict')
        verdicts[n] = verdict
        require(verdict in (*RUN, 'blocked', 'not run'), n + ' invalid verdict')
        if verdict in RUN:
            require(present(case.get('evidence')), n + ' missing evidence')
        else:
            require(present(case.get('reason')), n + ' missing reason')
        if verdict != 'pass':
            require(present(case.get('user_impact')), n + ' missing impact')
    if any(v in RUN for v in verdicts.values()):
        for key in ('board_revision', 'candidate_build', 'display_model', 'cable'):
            require(present(setup.get(key)), 'Missing setup.' + key)
            require(observations.get(key) == setup.get(key), 'Mismatched ' + key)

    dp_finished = None
    if verdicts['35'] in RUN:
        dp = obj(observations.get('displayport'), 'displayport')
        audio = boolean(dp, 'audio_in_scope', 'displayport')
        dp_finished = timestamp(dp.get('completed_at'))
        require(dp_finished is not None, '35 missing completion time or UTC offset')
        require(present(dp.get('limitations')), '35 record limitations or no observed issues')
        mode = setup.get('expected_mode')
        port = setup.get('display_port')
        require(present(mode) and present(port), '35 missing expected mode or port')
        passed = True
        for name in PHASES:
            phase = obj(dp.get(name), name)
            for key in ('display_model', 'cable'):
                if key in phase:
                    require(present(phase[key]) and phase[key] == setup.get(key),
                            name + ' mismatched ' + key)
            require(present(phase.get('evidence')), name + ' missing evidence')
            require(phase.get('port') == port, name + ' mismatched port')
            require(present(phase.get('mode')), name + ' missing observed mode')
            image = boolean(phase, 'image', name)
            passed &= image and phase.get('mode') == mode
            if audio:
                played = boolean(phase, 'audio_on_same_output', name)
                passed &= played
        require(passed == (verdicts['35'] == 'pass'), '35 verdict contradicts observations')

    if verdicts['36'] in RUN:
        media = obj(observations.get('media_box'), 'media_box')
        declared = boolean(media, 'displayport_declared', 'media_box')
        output = media.get('output')
        require(output in ('DisplayPort', 'HDMI'), '36 expected DisplayPort or HDMI')
        require(not declared or output == 'DisplayPort', '36 declared DisplayPort run required')
        start = timestamp(media.get('started_at'))
        require(start is not None, '36 missing start time or UTC offset')
        if output == 'DisplayPort':
            require(dp_finished is not None and start is not None and dp_finished < start,
                    '36 complete 35 before DisplayPort playback')
            require(media.get('port') == setup.get('display_port'), '36 wrong DisplayPort')
        require(present(media.get('port')), '36 missing port')
        for key in ('media_file', 'audio_path'):
            require(present(setup.get(key)) and media.get(key) == setup.get(key), '36 wrong ' + key)
        require(present(media.get('limitations')), '36 record limitations or no observed issues')
        values = [boolean(media, key, 'media_box') for key in ACTIONS]
        require(all(values) == (verdicts['36'] == 'pass'), '36 verdict contradicts observations')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record', type=Path)
    parser.add_argument('observations', type=Path)
    args = parser.parse_args()
    try:
        errors = validate(*(json.loads(path.read_text(encoding='utf-8-sig'))
                            for path in (args.record, args.observations)))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if errors:
        print('\n'.join(errors))
        return 1
    print('Record fields agree. Hardware results require separate evidence review.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
