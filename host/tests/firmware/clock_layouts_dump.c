/* Prints every clock layout (style by digit shape) as JSON: the settings page draws its clock preview from this table (host/maipai_body/clock_layouts.json, checked by test_clock_preview_layouts.py). */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "maipai_pages_core.h"
int main(void){printf("{");for(int s=0;s<4;s++)for(int f=0;f<3;f++){mpg_clock_layout_t l=mpg_clock_layout_look(s,f);
printf("%s\"%d_%d\":{\"dw\":%d,\"dh\":%d,\"bar\":%d,\"gap\":%d,\"cw\":%d,\"x0\":%d,\"y0\":%d,\"dy\":%d,\"big\":%d,\"ring\":%d,\"rcx\":%d,\"rcy\":%d,\"ax\":%d,\"ay\":%d,\"r\":%d,\"frame\":[%d,%d,%d,%d,%d,%d],\"widget\":%d,\"wr\":%d,\"cards\":%d,\"cy\":%d,\"cwd\":%d,\"ch\":%d,\"cx\":[%d,%d],\"gcx\":[%d,%d]}",(s||f)?",":"",s,f,l.digit_w,l.digit_h,l.bar,l.gap,l.colon_w,l.x0,l.y0,l.date_y,l.date_big,l.ring,l.ring_cx,l.ring_cy,l.ampm_x,l.ampm_y,l.seg_radius,l.frame_x,l.frame_y,l.frame_w,l.frame_h,l.frame_arm,l.frame_t,l.widget,l.widget_right,l.cards,l.card_y,l.card_w,l.card_h,l.card_x[0],l.card_x[1],l.gcx[0],l.gcx[1]);}printf("}\n");return 0;}
