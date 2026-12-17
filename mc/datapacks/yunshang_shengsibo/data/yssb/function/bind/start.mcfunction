# 进入绑定模式：60 秒内右键任意宠物（服务器宠物或访客宠物）
scoreboard players set @s yssb_bind_mode 1
scoreboard players set @s yssb_bind_cd 120
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客账号绑定台] ","color":"gold"},{"text":"已进入绑定模式：请在 60 秒内右键你想绑定的宠物（服务器宠物或访客宠物）。","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Bind] ","color":"gold"},{"text":"Bind mode entered: right-click the pet you want to bind within 60s (server or visitor pet).","color":"#e2e8f0"}]
playsound minecraft:block.amethyst_block.chime neutral @s ~ ~ ~ 0.6 1.2
