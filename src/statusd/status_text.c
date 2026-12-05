#include "statusd/status_text.h"

#include <stdio.h>
#include <string.h>

size_t status_text(char *text, size_t bytes, const latches *l) {
    size_t used = 0;
    text[0] = '\0';
    for (int a = 0; a < ACTION_COUNT && used < bytes; a++) {
        int n;
        if (l->cause[a] == CAUSE_FORECAST)
            n = snprintf(text + used, bytes - used,
                         "%-9s fired at t=%.3f by the forecast: strong-shaking probability %.3g\n",
                         policy_action_name(a), l->fired_at_s[a], l->fired_value[a]);
        else if (l->cause[a] == CAUSE_OVERRIDE)
            n = snprintf(text + used, bytes - used,
                         "%-9s fired at t=%.3f by the override: measured shaking %.3g g\n",
                         policy_action_name(a), l->fired_at_s[a], l->fired_value[a]);
        else
            n = snprintf(text + used, bytes - used, "%-9s not fired\n", policy_action_name(a));
        if (n < 0) break;
        used += (size_t)n;
    }
    return used < bytes ? used : bytes - 1;
}
