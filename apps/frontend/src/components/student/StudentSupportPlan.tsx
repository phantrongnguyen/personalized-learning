import { BarChart3, ChevronDown, ListChecks } from 'lucide-react';
import { useState } from 'react';
import { FIELDS } from '@shared/constants/fields';
import type { StudentSupportPlan } from '@shared/types';
import { StudentLearningComparison } from './StudentLearningComparison';

const contributionFormat = new Intl.NumberFormat('vi-VN', {
  maximumFractionDigits: 3,
  signDisplay: 'exceptZero',
});
const featureLabels = new Map<string, string>(FIELDS.map(({ key, label }) => [key, label]));

export function StudentSupportPlanPanel({ plan }: { plan?: StudentSupportPlan | null }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = plan?.steps.find((step) => step.id === selectedId);
  const indicators = plan?.indicators ?? [];
  const contributions = Object.entries(plan?.feature_contributions ?? {})
    .sort(([, a], [, b]) => Math.abs(b) - Math.abs(a));
  return (
    <section aria-labelledby="student-support-title" className="border-y border-slate-800 py-5">
      <h3 id="student-support-title" className="flex items-center gap-2 font-semibold text-white">
        <ListChecks className="h-5 w-5 shrink-0 text-brand-400" aria-hidden="true" />
        Gợi ý từ dự báo
      </h3>
      {plan?.cutoff_day != null && (
        <p className="mt-1 text-xs text-slate-400">
          {plan.historical ? 'Hồ sơ OULAD lịch sử' : 'Dữ liệu tại mốc 75%'} · Ngày {plan.cutoff_day} của học phần
        </p>
      )}
      {plan?.steps.length ? (
        <ol className="mt-3 divide-y divide-slate-800">
          {plan.steps.map((step, index) => (
            <li key={step.id} className="py-3 first:pt-1">
              <h4 className="text-sm font-semibold text-white">
                <button type="button" aria-pressed={selected?.id === step.id} aria-controls="student-learning-comparison"
                  onClick={() => setSelectedId(selected?.id === step.id ? null : step.id)}
                  className={`flex min-h-10 w-full items-center gap-2.5 rounded-md px-1 text-left hover:bg-brand-500/10 ${
                    selected?.id === step.id ? 'bg-brand-500/10 text-brand-300' : ''
                  }`}>
                  <span aria-hidden="true" className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-500/15 text-brand-300">
                    {index + 1}
                  </span>
                  <span className="min-w-0 flex-1 break-words">{step.title}</span>
                  <BarChart3 className="h-4 w-4 shrink-0 text-brand-400" aria-hidden="true" />
                </button>
              </h4>
              <div className="min-w-0 break-words pl-10">
                <p className="mt-1 text-sm text-slate-200">{step.action}</p>
                <p className="mt-1.5 text-xs text-slate-400"><strong>Căn cứ:</strong> {step.evidence}</p>
                <p className="mt-1 text-xs text-slate-400"><strong>Kiểm tra lại:</strong> {step.follow_up}</p>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-3 text-sm text-slate-400">
          {plan?.message || 'Chưa có gợi ý cho lần dự báo này.'}
        </p>
      )}
      <StudentLearningComparison indicators={indicators} referenceSize={plan?.reference_size}
        selectedKeys={selected?.metric_keys ?? []} />
      {!!contributions.length && (
        <details className="group mt-3 text-sm">
          <summary className="flex w-fit cursor-pointer list-none items-center gap-1.5 rounded text-brand-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-400">
            <ChevronDown className="h-4 w-4 shrink-0 group-open:rotate-180" aria-hidden="true" />
            Vì sao mô hình dự báo như vậy?
          </summary>
          <dl className="mt-3 max-w-sm divide-y divide-slate-800">
            {contributions.map(([feature, contribution]) => (
              <div key={feature} className="flex justify-between gap-3 py-2">
                <dt className="min-w-0 break-words text-slate-300">{featureLabels.get(feature) ?? feature}</dt>
                <dd className="shrink-0 text-right tabular-nums text-slate-300">
                  {contributionFormat.format(contribution)}{' '}
                  {Math.abs(contribution) < 0.0005 ? '· Không đáng kể' : contribution > 0 ? '· Tăng' : '· Giảm'}
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-2 text-xs text-slate-400">
            Đóng góp SHAP của {contributions.length} đầu vào vào mức nguy cơ dự báo (log-odds), không phải nguyên nhân không đạt.
          </p>
        </details>
      )}
    </section>
  );
}
