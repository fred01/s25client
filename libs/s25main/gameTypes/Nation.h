// Copyright (C) 2005 - 2021 Settlers Freaks (sf-team at siedler25.org)
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include <cstdint>

/// Nations (byte sized)
enum class Nation : uint8_t
{
    Africans,
    Japanese,
    Romans,
    Vikings,
    Babylonians,
    Slavs,
    Mayans,
    Apaches,
    Chinese,
    Indians
};
constexpr auto maxEnumValue(Nation)
{
    return Nation::Indians;
}

/// Number of native nations
constexpr unsigned NUM_NATIVE_NATIONS = 4;
