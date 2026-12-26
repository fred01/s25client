// Copyright (C) 2005 - 2021 Settlers Freaks (sf-team at siedler25.org)
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "helpers/EnumRange.h"
#include "helpers/Range.h"
#include "gameTypes/GameTypesOutput.h"
#include "gameData/BuildingConsts.h"
#include "gameData/BuildingProperties.h"
#include "gameData/DoorConsts.h"
#include "gameData/JobConsts.h"
#include "gameData/MilitaryConsts.h"
#include "gameData/NationConsts.h"
#include "gameData/ShieldConsts.h"
#include "gameData/ShipNames.h"
#include "gameData/ToolConsts.h"
#include <boost/preprocessor/seq/for_each.hpp>
#include <boost/preprocessor/stringize.hpp>
#include <boost/preprocessor/variadic/to_seq.hpp>
#include <boost/test/unit_test.hpp>

/// Tests of static game data, i.e. the constants defined in the source files
BOOST_AUTO_TEST_SUITE(StaticGameDataTests)

BOOST_AUTO_TEST_CASE(ToolMappingMatches)
{
#define TEST_TOOLMAP_SINGLE(s, _, Enumerator)                             \
    static_assert(TOOL_TO_GOOD[Tool::Enumerator] == GoodType::Enumerator, \
                  "Mismatch for " BOOST_PP_STRINGIZE(Enumerator));
    // Generate a static assert for each enumerator
#define TEST_TOOLMAP(...) BOOST_PP_SEQ_FOR_EACH(TEST_TOOLMAP_SINGLE, 0, BOOST_PP_VARIADIC_TO_SEQ(__VA_ARGS__))

    TEST_TOOLMAP(Tongs, Hammer, Axe, Saw, PickAxe, Shovel, Crucible, RodAndLine, Scythe, Cleaver, Rollingpin, Bow);
    BOOST_TEST(true);

#undef TEST_TOOLMAP_SINGLE
#undef TEST_TOOLMAP
}

BOOST_AUTO_TEST_CASE(NationSpecificJobBobs)
{
    // Helper is not nation specific
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Helper].getBobId(Nation::Vikings)
               == JOB_SPRITE_CONSTS[Job::Helper].getBobId(Nation::Africans));
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Helper].getBobId(Nation::Vikings)
               == JOB_SPRITE_CONSTS[Job::Helper].getBobId(Nation::Babylonians));
    // Soldiers are
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Vikings)
               != JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Africans));
    // Non native nations come after native ones
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Vikings)
               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Babylonians));
    // Same for scouts
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Vikings)
               != JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Africans));
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Vikings)
               < JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Babylonians));
    // Each new nation has its own block after the previous one
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Babylonians)
               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Slavs));
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Slavs)
               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Mayans));
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Mayans)
               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Apaches));
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Apaches)
               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Chinese));
    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::Chinese)
               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::Indians));
}

// Missing initializers of tables indexed by nation are silently zero, so check them when adding a nation
BOOST_AUTO_TEST_CASE(NationTablesAreComplete)
{
    for(const auto nation : helpers::enumRange<Nation>())
    {
        BOOST_TEST_INFO_SCOPE("Nation " << rttr::enum_cast(nation));
        BOOST_TEST_REQUIRE(NationNames[nation]);
        for(const char* shipName : ship_names[nation])
            BOOST_TEST(shipName);
        for(const auto i : helpers::range(NUM_MILITARY_BLDS))
        {
            BOOST_TEST(NUM_TROOPS[nation][i] > 0);
            BOOST_TEST(NUM_GOLDS[nation][i] > 0);
            BOOST_TEST(NUM_ARMOR[nation][i] > 0);
            BOOST_TEST((TROOPS_FLAG_OFFSET[nation][i] != DrawPoint(0, 0)));
            BOOST_TEST((BORDER_FLAG_OFFSET[nation][i] != DrawPoint(0, 0)));
        }
        BOOST_TEST((TROOPS_FLAG_HQ_OFFSET[nation] != DrawPoint(0, 0)));
        BOOST_TEST(DOOR_CONSTS[nation][BuildingType::Headquarters] != 0);
        BOOST_TEST((BUILDING_SIGN_CONSTS[nation][BuildingType::Barracks] != DrawPoint(0, 0)));
        BOOST_TEST((BUILDING_ARMOR_SIGN_CONSTS[nation][BuildingType::Barracks] != DrawPoint(0, 0)));
        BOOST_TEST(BUILDING_SMOKE_CONSTS[nation][BuildingType::Bakery].type != 0);
        BOOST_TEST((SHIELD_TYPES[nation] == GoodType::ShieldRomans) == (nation == Nation::Romans));
        for(const auto rank : helpers::range(NUM_SOLDIER_RANKS))
        {
            BOOST_TEST(HIT_SOLDIERS[nation][rank] != 0);
            for(const auto& anim : FIGHT_ANIMATIONS[nation][rank])
            {
                BOOST_TEST(anim.attacking[0] != 0);
                BOOST_TEST(anim.defending[2][7] != 0);
            }
        }
    }
}

BOOST_AUTO_TEST_CASE(ProductionBuildingsAreNobUsual)
{
    for(const auto bld : helpers::enumRange<BuildingType>())
    {
        if(!BuildingProperties::IsValid(bld))
            continue;
        // Only nobUsuals can produce wares (though not all do)
        if(!holds_alternative<std::nullopt_t>(BLD_WORK_DESC[bld].producedWare))
        {
            BOOST_TEST_INFO("bld: " << bld);
            BOOST_TEST(BuildingProperties::IsUsual(bld));
        }
    }
}

BOOST_AUTO_TEST_SUITE_END()
