// Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include "../resources/ResourceId.h"
#include "mygettext/mygettext.h"
#include <array>

struct PortraitInfo
{
    const char* name;
    ResourceId resourceId;
    unsigned int resourceIndex;
};

constexpr std::array Portraits{PortraitInfo{gettext_noop("Octavianus"), ResourceId("io"), 263},
                               PortraitInfo{gettext_noop("Julius"), ResourceId("io"), 251},
                               PortraitInfo{gettext_noop("Brutus"), ResourceId("io"), 252},
                               PortraitInfo{gettext_noop("Erik"), ResourceId("io"), 261},
                               PortraitInfo{gettext_noop("Knut"), ResourceId("io"), 256},
                               PortraitInfo{gettext_noop("Olof"), ResourceId("io"), 255},
                               PortraitInfo{gettext_noop("Yamauchi"), ResourceId("io"), 254},
                               PortraitInfo{gettext_noop("Tsunami"), ResourceId("io"), 253},
                               PortraitInfo{gettext_noop("Hakirawashi"), ResourceId("io"), 260},
                               PortraitInfo{gettext_noop("Shaka"), ResourceId("io"), 258},
                               PortraitInfo{gettext_noop("Todo"), ResourceId("io"), 262},
                               PortraitInfo{gettext_noop("Mnga Tscha"), ResourceId("io"), 257},
                               PortraitInfo{gettext_noop("Nabonidus"), ResourceId("io_new"), 7},
                               PortraitInfo{gettext_noop("Oleg"), ResourceId("io_new"), 21},
                               PortraitInfo{gettext_noop("Olga"), ResourceId("io_new"), 22},
                               PortraitInfo{gettext_noop("Svyatoslav"), ResourceId("io_new"), 23},
                               PortraitInfo{gettext_noop("Pakal"), ResourceId("io_new"), 24},
                               PortraitInfo{gettext_noop("Sak Kuk"), ResourceId("io_new"), 25},
                               PortraitInfo{gettext_noop("Jasaw"), ResourceId("io_new"), 26},
                               PortraitInfo{gettext_noop("Cochise"), ResourceId("io_new"), 27},
                               PortraitInfo{gettext_noop("Lozen"), ResourceId("io_new"), 28},
                               PortraitInfo{gettext_noop("Geronimo"), ResourceId("io_new"), 29},
                               PortraitInfo{gettext_noop("Qin Shi Huang"), ResourceId("io_new"), 30},
                               PortraitInfo{gettext_noop("Wu Zetian"), ResourceId("io_new"), 31},
                               PortraitInfo{gettext_noop("Zheng He"), ResourceId("io_new"), 32},
                               PortraitInfo{gettext_noop("Ashoka"), ResourceId("io_new"), 33},
                               PortraitInfo{gettext_noop("Akbar"), ResourceId("io_new"), 34},
                               PortraitInfo{gettext_noop("Lakshmibai"), ResourceId("io_new"), 35}};
