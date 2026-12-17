# 绑定成功：正式绑定分数覆盖旧值，退出绑定模式
scoreboard players operation @s yssb_bind = @s yssb_bind_try
scoreboard players set @s yssb_bind_mode 0
scoreboard players set @s yssb_bind_cd 0
playsound minecraft:entity.player.levelup neutral @s ~ ~ ~ 0.6 1.4
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客账号绑定台] ","color":"gold"},{"text":"账号 ","color":"#e2e8f0"},{"selector":"@s"},{"text":" 绑定成功！到访客驿站「寻宠台」右键即可指引宠物位置。","color":"#86efac"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Bind] ","color":"gold"},{"text":"Account ","color":"#e2e8f0"},{"selector":"@s"},{"text":" bound! Use the Find-Pet desk to locate it.","color":"#86efac"}]
