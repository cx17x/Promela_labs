/* Лабораторная 2, вариант 7: два манипулятора используют общую станцию.
 * Соглашение: манипулятор i записывает turn = 1-i, уступая другому.
 * Свойства и наблюдательные отметки описаны в README.md.
 */

mtype = { OUTSIDE, APPROACH, REQUESTING, WAITING, ENTERED,
          LOADING, UNLOADING, DONE, LEAVING, RELEASING };

mtype phase[2]; /* Текущая фаза каждого манипулятора: один элемент на номер 0 или 1. */
bool flag[2]; /* Собственный флаг запроса или удержания доступа; сохраняется до освобождения. */
byte turn = 0; /* Общая очередь: кому уступили при двух запросах; используется 0 или 1. */

/* Отметки ниже нужны для проверки свойств; они не управляют допуском в зону. */
bool request[2]; /* Запрос зарегистрирован, но манипулятор ещё не вошёл. */
bool inside[2]; /* Манипулятор находится внутри зоны и ещё не вышел полностью. */
bool requested_visit[2]; /* Для текущего посещения был запрос; помним до освобождения доступа. */
bool entered[2]; /* Манипулятор вошёл, но ещё не начал загрузку или выгрузку. */
bool exited[2]; /* Манипулятор полностью вышел, но ещё не снял свой флаг. */
bool new_request[2]; /* Начался новый запрос; отметка сохраняется до записи очереди. */

proctype Manipulator(byte me)
{
    byte other = 1-me;

    do
    :: phase[me] = APPROACH;   /* После подхода манипулятор остаётся снаружи общей зоны. */

       /* Поднимаем свой флаг и согласованно обновляем наблюдательные отметки. */
       d_step {
           flag[me] = true;
           request[me] = true;
           requested_visit[me] = true;
           new_request[me] = true;
           phase[me] = REQUESTING;
       }

       /* ОТДЕЛЬНЫЙ переход: между поднятием флага и записью очереди может действовать другой манипулятор. */
       d_step {
           turn = other;
           new_request[me] = false;
           phase[me] = WAITING;
       }

       /* Процесс заблокирован, пока другой запрашивает доступ и очередь отдана ему. */
       (!flag[other] || turn == me);

       d_step {
           inside[me] = true;
           request[me] = false;
           entered[me] = true;
           phase[me] = ENTERED;
           printf("robot=%d ENTER\n", me);
       }

       /* За посещение выбирается ОДНА операция; SPIN исследует оба варианта. */
       if
       :: d_step {
              phase[me] = LOADING;
              entered[me] = false;
              printf("robot=%d LOAD\n", me);
          }
       :: d_step {
              phase[me] = UNLOADING;
              entered[me] = false;
              printf("robot=%d UNLOAD\n", me);
          }
       fi;

       phase[me] = DONE;       /* В этой модели операция завершается за конечное число шагов. */
       phase[me] = LEAVING;    /* Манипулятор ещё внутри; станция остаётся занятой. */

       d_step {
           inside[me] = false;
           exited[me] = true;
           phase[me] = RELEASING;
           printf("robot=%d EXIT\n", me);
       }

       /* Снимаем флаг только ПОСЛЕ полного выхода. Значение turn не меняем. */
       d_step {
           flag[me] = false;
           requested_visit[me] = false;
           exited[me] = false;
           phase[me] = OUTSIDE;
           printf("robot=%d RELEASE\n", me);
       }
    od
}

init {
    atomic {
        phase[0] = OUTSIDE;
        phase[1] = OUTSIDE;
        run Manipulator(0);
        run Manipulator(1);
    }
}

#include "properties.pml"
