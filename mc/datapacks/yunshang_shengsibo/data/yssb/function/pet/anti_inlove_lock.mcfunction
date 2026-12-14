# 明确不做遗传：持续清除宠物园与访客区生物的求爱状态，禁止繁殖生崽
execute as @e[tag=yssb_pet] run data merge entity @s {InLove:0}
execute as @e[tag=yssb_visitor] run data merge entity @s {InLove:0}
