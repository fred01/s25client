-- Copyright (C) 2005 - 2026 Settlers Freaks <sf-team at siedler25.org>
--
-- SPDX-License-Identifier: GPL-2.0-or-later

-- World Capitals: every nation starts at its capital. The slots belong to the places. There is no event for swapping
-- places in the lobby, so the nations are assigned again when the game is started. Changing the nation of a human player
-- resets "ready", which rejects this first start: tell the host to press the button again.

function getRequiredLuaVersion()
    return 1
end

-- Same order as CAPITALS in gen_world_map.py
local places = {
    { name = "Rome", nation = NAT_ROMANS },
    { name = "Birka", nation = NAT_VIKINGS },
    { name = "Kyiv", nation = NAT_SLAVS },
    { name = "Babylon", nation = NAT_BABYLONIANS },
    { name = "Timbuktu", nation = NAT_AFRICANS },
    { name = "Kyoto", nation = NAT_JAPANESE },
    { name = "Tikal", nation = NAT_MAYANS },
    { name = "Apacheria", nation = NAT_APACHES },
}

rttr:RegisterTranslations(
{
    en =
    {
        title = "World Capitals",
        again = "The nations now match the swapped places. Please start the game again.",
        intro = "Your capital: %s\n\nEight nations share the world. The Old World is connected by land, but America and Japan can only be reached by ship. Ships also sail up the great rivers. Build harbours early and look for free harbour places on the other coasts.",
        Rome = "Rome", Birka = "Birka", Kyiv = "Kyiv", Babylon = "Babylon", Timbuktu = "Timbuktu", Kyoto = "Kyoto", Tikal = "Tikal", Apacheria = "Apacheria",
    },
    de =
    {
        title = "Hauptstädte der Welt",
        again = "Die Völker passen jetzt zu den getauschten Plätzen. Bitte startet das Spiel noch einmal.",
        intro = "Eure Hauptstadt: %s\n\nAcht Völker teilen sich die Welt. Die Alte Welt ist über Land verbunden, Amerika und Japan sind nur mit dem Schiff zu erreichen. Schiffe fahren auch die großen Flüsse hinauf. Baut früh Häfen und sucht freie Hafenplätze an den anderen Küsten.",
        Rome = "Rom", Birka = "Birka", Kyiv = "Kiew", Babylon = "Babylon", Timbuktu = "Timbuktu", Kyoto = "Kyoto", Tikal = "Tikal", Apacheria = "Apacheria",
    },
    ru =
    {
        title = "Столицы мира",
        again = "Народы приведены в соответствие с новыми местами. Запустите игру ещё раз.",
        intro = "Ваша столица: %s\n\nВосемь народов делят мир. Старый Свет соединён сушей, а до Америки и Японии можно добраться только на кораблях. Корабли ходят и вверх по большим рекам. Стройте гавани пораньше и ищите свободные места для гаваней на других берегах.",
        Rome = "Рим", Birka = "Бирка", Kyiv = "Киев", Babylon = "Вавилон", Timbuktu = "Тимбукту", Kyoto = "Киото", Tikal = "Тикаль", Apacheria = "Апачерия",
    },
})

-- Printed by gen_world_map.py, because the map format has no polar bears
local polarBears = {
    {77, 10}, {78, 11}, {62, 17}, {62, 19}, {325, 21}, {64, 22}, {323, 23}, {84, 25}, {105, 25}, {312, 25}, {110, 26}, {353, 26}, {365, 26}, {86, 27}, {86, 28}, {154, 28}, {222, 28}, {271, 28}, {72, 29}, {254, 29}, {273, 30}, {84, 31}, {225, 32}, {264, 32}
}

local savegame, singlePlayer = false, false

local function assignNations()
    if savegame then return false end
    local humanChanged = false
    for i, place in ipairs(places) do
        local player = rttr:GetPlayer(i - 1)
        -- nil: this game version does not know the nation yet
        if place.nation ~= nil and player:GetNation() ~= place.nation then
            player:SetNation(place.nation)
            humanChanged = humanChanged or player:IsHuman()
        end
        if player:IsAI() then
            player:SetName(place.name)
        end
    end
    return humanChanged
end

function onSettingsInit(isSinglePlayer, isSavegame)
    savegame, singlePlayer = isSavegame, isSinglePlayer
    return true -- anything else disables the script
end

function onSettingsReady()
    if savegame then return end
    -- America and Japan can only be conquered from the sea
    rttr:SetAddon(ADDON_SEA_ATTACK, 0)
    if singlePlayer then
        for i = 0, rttr:GetNumPlayers() - 1 do
            if rttr:GetPlayer(i):IsFree() then rttr:GetPlayer(i):SetAI(3) end
        end
    end
    assignNations()
end

-- Also called for the host when the game is started
function onPlayerReady(playerIdx)
    if assignNations() then
        rttr:MsgBox(_("title"), _("again"))
    end
end

function getAllowedChanges()
    return {
        ["general"] = true, ["addonsAll"] = true, ["swapping"] = true, ["playerState"] = true,
        ["ownNation"] = false, ["aiNation"] = false,
    }
end

function onStart(isFirstStart)
    if not isFirstStart then return end
    for _, pt in ipairs(polarBears) do
        rttr:GetWorld():AddAnimal(pt[1], pt[2], SPEC_POLARBEAR)
    end
    local player = rttr:GetLocalPlayerIdx()
    local place = places[player + 1]
    if place then
        rttr:MissionStatement(player, _("title"), string.format(_("intro"), _(place.name)))
    end
end
