// Copyright (C) 2005 - 2021 Settlers Freaks (sf-team at siedler25.org)
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "nofArmorer.h"
#include "EventManager.h"
#include "GamePlayer.h"
#include "GlobalGameSettings.h"
#include "Loader.h"
#include "SerializedGameData.h"
#include "SoundManager.h"
#include "addons/const_addons.h"
#include "buildings/nobUsual.h"
#include "network/GameClient.h"
#include "ogl/glArchivItem_Bitmap_Player.h"
#include "world/GameWorld.h"
#include "gameData/JobConsts.h"
#include "gameData/ShieldConsts.h"

nofArmorer::nofArmorer(const MapPoint pos, const unsigned char player, nobUsual* workplace)
    : nofWorkman(Job::Armorer, pos, player, workplace), sword_shield(false)
{}

void nofArmorer::Serialize(SerializedGameData& sgd) const
{
    nofWorkman::Serialize(sgd);

    sgd.PushBool(sword_shield);
}

nofArmorer::nofArmorer(SerializedGameData& sgd, const unsigned obj_id)
    : nofWorkman(sgd, obj_id), sword_shield(sgd.PopBool())
{}

void nofArmorer::DrawWorking(DrawPoint drawPt)
{
    constexpr helpers::EnumArray<DrawPoint, Nation> offsets = {
      {{-10, 15}, {-11, 9}, {-14, 16}, {-19, 1}, {-11, 9}, {-30, 18}, {-28, 18}, {-36, 15}, {-36, 18}, {-35, 15}}};

    constexpr unsigned max_id = 280;
    const unsigned now_id = GAMECLIENT.Interpolate(max_id, current_ev);
    if(now_id < 200)
    {
        const Nation wpNation = workplace->GetNation();
        const unsigned plColor = world->GetPlayer(player).color;

        LOADER.GetPlayerImage("rom_bobs", 16 + (now_id % 8))
          ->DrawFull(drawPt + offsets[wpNation], COLOR_WHITE, plColor);

        if((now_id % 8) == 5)
        {
            world->GetSoundMgr().playNOSound(52, *this, now_id / 8);
            was_sounding = true;
        }
    }
}

unsigned short nofArmorer::GetCarryID() const
{
    if(sword_shield)
        return 56;
    else
    {
        // Je nach Nation einen bestimmtem Schild fertigen
        switch(world->GetPlayer(player).nation)
        {
            case Nation::Africans: return 60; //-V525
            case Nation::Japanese: return 58;
            case Nation::Romans: return 57;
            case Nation::Vikings: return 59;
            case Nation::Babylonians: return 58; // babylonians use japanese shield carry-animation
            case Nation::Slavs: return 59;       // slavs use viking shield carry-animation
            case Nation::Mayans: return 60;      // mayans use african shield carry-animation
            case Nation::Apaches: return 60;     // apaches use african shield carry-animation
            case Nation::Chinese: return 58;     // same shield as the Japanese
            case Nation::Indians: return 58;     // same shield as the Japanese
        }
        RTTR_Assert(false);
        return 0;
    }
}

void nofArmorer::HandleDerivedEvent(const unsigned /*id*/)
{
    switch(state)
    {
        case State::Waiting1:
        {
            if(!world->GetGGS().isEnabled(AddonId::HALF_COST_MIL_EQUIP) || !sword_shield)
            {
                // LOG.write(("armorer handlewait1 - consume wares %i \n",player);
                nofWorkman::HandleStateWaiting1();
            } else
            {
                // Nach 1. Warten wird gearbeitet
                current_ev = GetEvMgr().AddEvent(this, JOB_CONSTS[job_].work_length, 1);
                state = State::Work;
                workplace->is_working = true;
                // LOG.write(("armorer handlewait1 - no consume wares %i \n",player);
            }
        }
        break;
        case State::Work:
        {
            HandleStateWork();
        }
        break;
        case State::Waiting2:
        {
            HandleStateWaiting2();
        }
        break;
        default: break;
    }
}

bool nofArmorer::AreWaresAvailable() const
{
    return workplace->WaresAvailable() || (world->GetGGS().isEnabled(AddonId::HALF_COST_MIL_EQUIP) && sword_shield);
}

helpers::OptionalEnum<GoodType> nofArmorer::ProduceWare()
{
    sword_shield = !sword_shield;

    if(sword_shield)
        return GoodType::Sword;
    else
        return SHIELD_TYPES[world->GetPlayer(player).nation];
}
