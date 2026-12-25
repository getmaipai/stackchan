/* Host renderer only: the unit's lvgl allocator (patch SF292, main/hal/maipai_lv_mem.c) is custom and needs the ESP heap. The renderer
 * keeps everything in ordinary memory, so these five core calls are plain malloc and free. Placement: development machine. */
#include <stdlib.h>
#include "lvgl.h"

void* lv_malloc_core(size_t size) { return malloc(size); }
void* lv_realloc_core(void* p, size_t new_size) { return realloc(p, new_size); }
void lv_free_core(void* p) { free(p); }
void lv_mem_monitor_core(lv_mem_monitor_t* mon_p) { (void)mon_p; }
lv_result_t lv_mem_test_core(void) { return LV_RESULT_OK; }
void lv_mem_init(void) {}
void lv_mem_deinit(void) {}
