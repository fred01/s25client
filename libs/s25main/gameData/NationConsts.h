// Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include "helpers/EnumArray.h"
#include "mygettext/mygettext.h"
#include "gameTypes/Nation.h"

constexpr helpers::EnumArray<const char*, Nation> NationNames = {
  gettext_noop("Africans"),    gettext_noop("Japanese"), gettext_noop("Romans"), gettext_noop("Vikings"),
  gettext_noop("Babylonians"), gettext_noop("Slavs"),    gettext_noop("Mayans"), gettext_noop("Apaches"),
  gettext_noop("Chinese"),     gettext_noop("Indians")};

/// Konvertierungstabelle von RttR-Nation-Indizes in Original-S2-Nation-Indizes
constexpr helpers::EnumArray<unsigned char, Nation> NATION_RTTR_TO_S2 = {
  3, 2, 0, 1, 0, 0, 0, 0, 0, 0 /* New nations get the roman figures where no others are used */
};

/// True if the soldier and scout images of the nation in jobs.bob are complete figures.
/// Otherwise they are only overlays which are drawn over the common body of all workers
constexpr helpers::EnumArray<bool, Nation> HAS_COMPLETE_SOLDIER_SPRITES = {false, false, false, false, false,
                                                                           true,  true,  true,  true,  true};
