# Задания Green на английском

На машине с авторизованным Codex CLI сформируйте план из английской команды. Укажите нужные номера Green от 1 до 6 или дайте Codex распределить задания между свободными номерами.

```bash
python3 -m green_city.task_planner \
  'Wait for the walk signal before Green 4 crosses the street. Have Greens 2 and 5 meet and talk at the market. Green 1 should score a football goal. Green 6 should patrol the quay and signal the boats. Green 3 should run along the waterfront and stop.' \
  > city-plan.json
```

Доступны переход по сигналу, остановка у рынка с западного или восточного подхода, разговор двух Green у рынка, футбольный гол, обход набережной, сигнал судам после обхода и пробежка с остановкой. Запускаются только Green с назначением. Каждый появляется в исходной точке выбранного маршрута при сбросе эпизода. Если запрос включает недоступное действие или конфликт станций, планировщик сообщает причину и завершается с ненулевым кодом.

Передайте `city-plan.json` на mlrig. Используйте обученные веса для улицы, ходьбы и бега и закреплённый runtime. `COAST` указывает на собранный пакет Порта Лазурного. `TAKE` задаёт новый каталог для артефактов.

```bash
bash scripts/run_green_city_77_.sh "$TAKE" --seed 17 \
  --task-plan /absolute/path/to/city-plan.json --coast "$COAST" --record-poses \
  --checkpoint "$STREET_ACTOR" --phase-checkpoint "$WALK_ACTOR" --run-checkpoint "$RUN_ACTOR"
bash scripts/render_green_city_77_.sh "$TAKE" "$RENDER" --preview
```

`fleet-result.json` связывает `robot` и `assigned_task` с маршрутом, наблюдениями и исходом. Рядом сохраняется исходный `task-plan.json`, его SHA-256 входит в отчёт. Повторный запуск с тем же планом, seed и весами воспроизводит назначения без нового запроса к Codex.
