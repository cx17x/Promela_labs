/* Двенадцать требований; требования к каждому манипулятору записаны для номеров 0 и 1.
 * Без X: формулы не должны зависеть от количества действий обновления отметок.
 */
#define loading(i)   (phase[i] == LOADING)
#define unloading(i) (phase[i] == UNLOADING)
#define work(i)      (loading(i) || unloading(i))
#define done(i)      (phase[i] == DONE)

/* Блок 1: запрос и получение доступа. Исходные номера требований сохранены. */
ltl p04_request_before_entry_0 { [] (inside[0] -> requested_visit[0]) }
ltl p04_request_before_entry_1 { [] (inside[1] -> requested_visit[1]) }

ltl p02_no_starvation_0 { [] (request[0] -> <> inside[0]) }
ltl p02_no_starvation_1 { [] (request[1] -> <> inside[1]) }

ltl p03_progress {
    [] ((request[0] || request[1]) -> <> (inside[0] || inside[1]))
}

/* Блок 2: безопасное нахождение в зоне и работа на станции. */
ltl p01_mutex { [] !(inside[0] && inside[1]) }

ltl p09_flag_held_0 { [] (inside[0] -> flag[0]) }
ltl p09_flag_held_1 { [] (inside[1] -> flag[1]) }

ltl p05_work_inside_0 { [] (work(0) -> inside[0]) }
ltl p05_work_inside_1 { [] (work(1) -> inside[1]) }

ltl p06_start_before_exit_0 {
    [] (entered[0] -> (inside[0] U (inside[0] && work(0))))
}
ltl p06_start_before_exit_1 {
    [] (entered[1] -> (inside[1] U (inside[1] && work(1))))
}

ltl p12_one_operation_kind_0 { [] !(loading(0) && unloading(0)) }
ltl p12_one_operation_kind_1 { [] !(loading(1) && unloading(1)) }

/* Блок 3: завершение операции, выход и освобождение доступа. */
/* Операция должна завершиться в этом посещении; DONE следующего посещения не засчитывается. */
ltl p11_operation_finishes_0 {
    [] (work(0) -> (inside[0] U (inside[0] && done(0))))
}
ltl p11_operation_finishes_1 {
    [] (work(1) -> (inside[1] U (inside[1] && done(1))))
}

ltl p07_no_restart_before_exit_0 { [] (done(0) -> (!work(0) W !inside[0])) }
ltl p07_no_restart_before_exit_1 { [] (done(1) -> (!work(1) W !inside[1])) }

ltl p08_eventual_exit_0 { [] (done(0) -> <> !inside[0]) }
ltl p08_eventual_exit_1 { [] (done(1) -> <> !inside[1]) }

ltl p10_release_before_request_0 {
    [] (exited[0] -> (!new_request[0] U (!flag[0] && !new_request[0])))
}
ltl p10_release_before_request_1 {
    [] (exited[1] -> (!new_request[1] U (!flag[1] && !new_request[1])))
}
