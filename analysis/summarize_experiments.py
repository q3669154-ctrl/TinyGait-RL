from pathlib import Path
import csv
import hashlib
import json
import math
from collections import Counter

ROOT = Path(__file__).resolve().parents[1] / 'experiments' / 'v0.1.0'


def summarize(path):
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    rewards = [float(row['reward']) for row in rows if row['reward']]
    print(path.name, len(rows), dict(Counter(row['status'] for row in rows)))
    print('columns:', ', '.join(reader.fieldnames))
    print('first / last distance:', rows[0]['before_cm'], rows[-1]['after_cm'] or 'missing')
    print('reward:', round(math.fsum(rewards), 6))
    return rows


def main():
    baseline = ROOT / 'EXP001_baseline'
    training = summarize(baseline / 'training.csv')
    for episode in range(16, 21):
        rows = [row for row in training if int(row['episode']) == episode]
        reward = math.fsum(float(row['reward']) for row in rows if row['reward'])
        print('episode / reward / recovered:', episode, round(reward, 6),
              sum(row['status'] == 'recovered' for row in rows))

    evaluation = ROOT / 'EXP002_greedy_test'
    rows = summarize(evaluation / 'evaluation.csv')
    summarize(evaluation / 'evaluation_attempt_01.csv')
    cycle = rows[4:]
    expected = [('1400', '1700', '2', '1400', '1800'),
                ('1400', '1800', '3', '1400', '1700')]
    fields = ('upper', 'lower', 'action', 'next_upper', 'next_lower')
    if [tuple(row[key] for key in fields) for row in cycle] == expected * 48:
        print('evaluation: 48 repetitions of the two-action cycle after step 4')
    print('evaluation epsilon:', sorted({float(row['epsilon']) for row in rows}))

    raw = (baseline / 'checkpoint.json').read_bytes()
    checkpoint = json.loads(raw)
    low, high = checkpoint['range']
    actions = checkpoint['actions']
    grid = range(low, high + 1, 50)
    poses = [(upper, lower) for upper in grid for lower in grid]
    ranking = {
        pose: sorted(
            ((value, i) for i, (value, (axis, delta)) in enumerate(zip(row, actions))
             if low <= pose[axis] + delta <= high),
            reverse=True,
        )
        for pose, row in zip(poses, checkpoint['q'])
    }
    values = [value for candidates in ranking.values() for value, _ in candidates]
    print('checkpoint completed:', checkpoint['completed'])
    print('checkpoint sha256:', hashlib.sha256(raw).hexdigest())
    print('legal entries / min / max:', len(values), min(values), max(values))
    print('positive / negative / zero:',
          sum(v > 0 for v in values), sum(v < 0 for v in values), sum(v == 0 for v in values))
    for pose in ((1400, 1700), (1400, 1800)):
        print('pose / top two (Q, action):', pose, ranking[pose][:2])


if __name__ == '__main__':
    main()
