# Один entropy-off pilot после matched диагностики

Измерения: matched raw observations326/454 дают std.3354→.3495,
entropy13.983→15.714 и expected raw clipping≈1.9→2.6%. На одинаковых начальных
raw q/dq/root/obs8env checkpoint326 mean median2.49s, stochastic1.64s,
native failures0/8→5/8. Entropy gradient систематически увеличивает std;
его RMS≈15% от surrogate RMS, поэтому это проверяемая гипотеза, не доказанная
полная причина регрессии. В обоих regimes все8fail; изменение не обещает stand PASS.

Единственное изменение learning: `--entropy_coef 0` вместо.005. Std остаётся
обучаемым, веса/normalizer/Adam moments/step/adaptive LR/RNG восстанавливаются;
никакого ручного shrinking std, новых gains/scales/reward/gamma/lambda/grid.
Исходный contractv2 observation/action/reward/termination неизменён. Algorithm
config до/после и parent checkpoint SHA сохраняются в resume-protocol.json и
каждом checkpoint infos. Это controlled algorithm intervention, не exact resume
прежнего objective. Нет молчаливого drift или fresh-noise restart.

Явная baseline arm — исторический v18: checkpoint326→128updates entropy.005.
Intervention arm стартует **от того же326**, а не заменяет/стирает454; оба learned
checkpoints326/454 сохраняются. Сверить первый реальный collected rollout/model/
Adam/normalizer/RNG intervention с v18: изменения objective ещё не могли повлиять
на sampling до первого update. Это сильнее сравнения одной scalar reward curve.

Предварительные условия: все4matched arms завершились, fixed horizons и frozen
algorithm state/initial raw equality проверены; native1debug/2frozen-reset на final
source exit0 и full relevant source suite PASS. Native regressions max180s/run.
Затем один64env×128updates=262144transitions, seed20261116, trace_stride32,
wall2400s (40min), periodic checkpoints каждые16updates. Final exact fixed-rollout
replay выполняет20дополнительных Adam calls, всего2580actual calls при128updates.
Все failure episodes/terminal transitions, every1ms guards и everycontrol finite
checks сохранены. GPU0<20GiB/новыеoutputs<8GiB; остальные jobs/tunnel неизменны.

Сравнить all64first-episode survival/native failures до/после и с454baselinearm,
first/last16training windows, timeouts, entropy/std/clipping, реальные gradients/
KL/value/reward components. Reward не PASS. При отсутствии улучшения/регрессии
остановиться с causal gap; никаких дополнительных128updates, seeds или вариантов.
Даже при улучшении этот план не разрешает motion/heldout: для них нужны надёжный
stand и дополнительный явно объявленный budget. Frozen61s/3heldout/10m/RMSE/stop
acceptance не меняется. #30/#31/100env/factory не запускать.
