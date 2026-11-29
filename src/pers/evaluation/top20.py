"""Extended ranking metrics with the same reference profile and band as top 10."""
import statistics

import numpy as np

from pers.evaluation.metrics import GAP_QUANTILES, _load_band, _unique_by_user
from pers.evaluation.relevance import evaluate_stored
from pers.profiles import effective_proficiency


def evaluate_top20(rankings, labels, profiles, config_path):
    return _evaluate_extended(rankings, labels, profiles, config_path, k=20, previous_k=10)


def evaluate_top50(rankings, labels, profiles, config_path):
    return _evaluate_extended(rankings, labels, profiles, config_path, k=50, previous_k=20)


def _evaluate_extended(rankings, labels, profiles, config_path, *, k, previous_k):
    low, high = _load_band(config_path)
    ranked = _unique_by_user(rankings, 'rankings')
    labelled = _unique_by_user(labels, 'labels')
    if set(ranked) != set(labelled) or not set(ranked) <= set(profiles):
        raise ValueError('extended rankings, labels and profiles have mismatched users')
    top = []
    ratios, all_gaps = [], []
    total_items = short_lists = 0
    for user, ranking in ranked.items():
        if ranking.candidate_set_id != labelled[user].candidate_set_id:
            raise ValueError('extended ranking and labels refer to different candidate sets')
        items = ranking.items[:k]
        top.append((user, tuple(item.problem_id for item in items)))
        total_items += len(items)
        short_lists += len(items) < k
        gaps = []
        for item in items:
            proficiency, _ = effective_proficiency(profiles[user], item.tags)
            if item.rating is not None and proficiency is not None:
                gaps.append(float(item.rating - proficiency))
        if gaps:
            ratios.append(sum(low <= gap <= high for gap in gaps)/len(gaps))
            all_gaps.extend(gaps)

    result = evaluate_stored(top, {user: label.problem_ids for user, label in labelled.items()}, k=k)
    rows = result.pop('per_user')
    added_hits = sum(rank > previous_k for row in rows for rank in row['hit_ranks'])
    newly_hit = sum(bool(row['hit_ranks']) and row['hit_ranks'][0] > previous_k for row in rows)
    return dict(result, k=k, macro_band_ratio=statistics.mean(ratios) if ratios else None,
                band_ratio_users=len(ratios), gap_mean=statistics.mean(all_gaps) if all_gaps else None,
                gap_quantiles={q: float(np.quantile(all_gaps, q)) for q in GAP_QUANTILES} if all_gaps else None,
                total_items=total_items, valid_items=len(all_gaps), short_lists=short_lists,
                added_hit_pairs=added_hits, additional_users_with_hit=newly_hit,
                added_hits_per_labelled_user=added_hits/result['ranking_users'] if result['ranking_users'] else None)


def comparison_payload(models, top10_summary, top20_by_truth, *, top50_by_truth=None, stage='validation'):
    def aggregate(values):
        valid = [value for value in values if value is not None]
        return dict(mean=statistics.mean(valid) if valid else None,
                    std=statistics.stdev(valid) if len(valid)>1 else None)

    def display(value, percent=False):
        if value is None:
            return 'N/A'
        return f'{value:.2%}' if percent else f'{value:.4f}'

    result = {}
    title = 'Top 10, Top 20 và Top 50' if top50_by_truth is not None else 'Top 10 và Top 20'
    lines = [f'# {stage.title()}: {title}', '',
             'Các giá trị K lấy từ cùng một lượt xếp hạng trên toàn bộ candidates. '
             'Precision@K chia cho K. Các mô hình nhiều seed báo trung bình.', '']
    for truth, reports in top20_by_truth.items():
        by_model = {}
        lines += [f'## {truth.title()}', '',
                  '| Model | K | Precision | Recall | NDCG | Hit Rate | MRR | Band Ratio | Mean Gap |',
                  '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for family, branches in top10_summary.items():
            runs = [dict(run=m['run'], seed=m['seed'], **reports[family, m['seed']])
                    for m in models if m['model'] == family]
            top10 = branches[truth]
            metrics = tuple(top10)
            increments = ('added_hit_pairs', 'additional_users_with_hit', 'added_hits_per_labelled_user')
            top20 = {name: aggregate([r[name] for r in runs]) for name in metrics}
            incremental = {name: aggregate([r[name] for r in runs]) for name in increments}
            model_result = {'top10': top10, 'top20': top20, 'incremental': incremental, 'per_seed_top20': runs}
            levels = [(10, top10), (20, top20)]
            if top50_by_truth is not None:
                runs50 = [dict(run=m['run'], seed=m['seed'], **top50_by_truth[truth][family, m['seed']])
                          for m in models if m['model'] == family]
                top50 = {name: aggregate([r[name] for r in runs50]) for name in metrics}
                model_result.update(top50=top50, per_seed_top50=runs50, incremental_21_to_50={
                    name: aggregate([r[name] for r in runs50]) for name in increments})
                levels.append((50, top50))
            by_model[family] = model_result
            for k, branch in levels:
                values = [display(branch[name]['mean'], name in
                          {'macro_precision', 'macro_recall', 'macro_hit_rate', 'macro_band_ratio'}) for name in metrics]
                lines.append('| ' + ' | '.join([family, str(k), *values]) + ' |')
        lines += ['', '| Model | Bài trúng thêm mỗi user có nhãn | User lần đầu có hit ở hạng 11–20 |',
                  '| --- | ---: | ---: |']
        for family, entry in by_model.items():
            increments = entry['incremental']
            hits = display(increments['added_hits_per_labelled_user']['mean'])
            users = display(increments['additional_users_with_hit']['mean'])
            lines.append(f'| {family} | {hits} | {users} |')
        lines.append('')
        if top50_by_truth is not None:
            lines += ['| Model | Hit thêm mỗi user có nhãn ở hạng 21–50 | User có hit đầu tiên ở hạng 21–50 |',
                      '| --- | ---: | ---: |']
            for family, entry in by_model.items():
                additions = entry['incremental_21_to_50']
                hits = display(additions['added_hits_per_labelled_user']['mean'])
                users = display(additions['additional_users_with_hit']['mean'])
                lines.append(f'| {family} | {hits} | {users} |')
            lines.append('')
        result[truth] = by_model
    return result, '\n'.join(lines)
