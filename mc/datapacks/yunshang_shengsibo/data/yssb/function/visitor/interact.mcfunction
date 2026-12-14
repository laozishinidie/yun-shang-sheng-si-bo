# 玩家右键访客宠物交互命中框（仅展示公开名片信息，绝不含 IP/域名/配置/商家名）
advancement revoke @s only yssb:interact/visitor
execute as @s at @s at @e[tag=yssb_visitor_interact,limit=1,sort=nearest,distance=..6] run function yssb:visitor/handle_click
