"""Imagined correspondence only. No shelter, payment or health data enters a reply."""

# Each reader has a different voice. Counts are local to a topic and a friendship.
_CAT_TO_PERSON = {
    "sun": (
        "好呀，把窗帘拉开一爪宽。|你把手伸到光里，|我把影子搭在你手心。",
        "阳光有点像一张薄饼，|我用胡须量过了，|最暖的那半边给你。",
        "你捧着一小块阳光时，|我想在上面轻轻踩一下。|这样你也有一枚猫爪印了。",
    ),
    "seat": (
        "谢谢你留的座位。|我会把自己团成逗号，|陪你把今天读完。",
        "我只占一小块地方，|刚好够把尾巴垂下来，|在你的手背上画一个圈。",
        "那我就坐在你身边，|你翻书，我打盹。|等你翻页时我再睁开一只眼。",
    ),
    "dream": (
        "想梦见一本很厚的书，|你翻到哪一页，|我就趴在哪一页。",
        "想梦见你有了胡须。|风一吹，咱们就同时知道|哪一边的花开了。",
        "梦里有一间小小的邮局，|我坐在窗边值夜班，|只给你的信盖梅花章。",
    ),
    "note": (
        "给这封信夹上一根胡须吧，|下次再翻到这一页，|它就轻轻挠一下你的手心。",
        "信纸边上空了一小块，|够我把下巴搁在那儿，|安安静静陪你一会儿。",
        "我的落款有点歪，|因为最后一笔，|我想用尾巴尖来写。",
    ),
    "month": (
        "想请你当我的窗边邻居。|要是你也看见一只麻雀，|就算咱们打过招呼了。",
        "给你画了一扇小窗，|窗台上空着一只花盆。|你想种什么颜色的花？",
        "假如那盆花开了，|我负责把鼻子凑过去，|你负责数我打几个喷嚏。",
        "有些雨点跑得真快。|咱们各挑一滴，看谁的|先滑到窗框底下，好吗？",
        "我想把雨后的彩虹拆开，|挑一根你喜欢的颜色，|绕在你的铅笔上。",
        "写字写累了就歇一下。|把手摊开，想象我在上面|放了一只暖乎乎的小爪。",
        "如果今晚有一阵凉风，|请你把窗户开一条缝，|让我寄来的呼噜声挤进去。",
        "想把云朵铺在窗台上。|你枕一头，我枕一头，|醒来再比谁的头发更翘。",
        "我在信里藏了一片落叶。|找不到也没关系，|想象它转一圈再落在你肩上。",
        "天黑得早也有好处，|窗玻璃会变成镜子。|咱俩可以一起练习慢眨眼。",
        "想送你一个毛线团，|你往回绕一圈，|就能收回一点跑远的暖意。",
        "十二封信排成一扇窗，|每一格都是一小段陪伴。|哪一格最想让你停一停？",
    ),
}

_CAT_TO_PET = {
    "sun": (
        "你从东边晒起，我从西边。|等影子在窗台上碰头，|就算咱们击过掌了。",
        "把那束光分成两条鱼吧，|你追左边，我追右边，|谁都别撞上椅子腿。",
        "一小块阳光够两只爪子。|你伸左爪，我伸右爪，|换着晒也很公平。",
    ),
    "seat": (
        "我带一只纸箱来。|你坐左边，我坐右边，|尾巴一起垂在外面。",
        "要不要把座位挪到窗边？|两双耳朵一起听，|就能听出风往哪儿跑了。",
        "我坐下会先转个圈。|你也转一个，咱俩就成了|一对挨得很近的句号。",
    ),
    "dream": (
        "想和你各坐一弯月亮，|沿着屋檐慢慢划过去，|看看星星怕不怕痒。",
        "梦里有一条纸箱隧道，|你从那头，我从这头，|在中间碰碰鼻子吧。",
        "想梦见两条一样的尾巴，|一条归你，一条归我。|猜猜谁会先追错？",
    ),
    "note": (
        "我用爪子按住信纸，|你帮我按住另一角吧，|别让风偷走我的落款。",
        "这封信有一行隐形字，|要两只小鼻子凑在一起，|才能闻到我的问候。",
        "我把回信用尾巴卷了卷，|打开时要是它弹起来，|就当我跟你扑了个满怀。",
    ),
    "month": (
        "咱们开一间纸箱邮局吧。|你来挑门口的招牌，|我负责把窗口掏圆。",
        "邮局的门铃用什么好？|我想挂一片干树叶，|一碰就沙沙地响。",
        "咱俩的爪印排在一起，|一大一小也好，一样也好，|都可以当邮局的印章。",
        "雨水打在纸箱顶上时，|咱俩就轻轻敲着地板，|给每滴雨都回个信。",
        "咱们给风留一个信口吧，|它只要轻轻吹一声，|你我的耳朵就都能收到。",
        "想给咱们的信画张地图。|从你最爱打盹的角落，|走几步能到我的纸箱？",
        "今天想开一趟慢车，|让你我趴在软垫车厢里，|看一整天的影子走过去。",
        "邮局要是开到月亮上，|咱俩可以把信折成小船，|沿着银河一只只放走。",
        "咱们给树寄一封信吧。|请它挑一片带花纹的叶子，|给你当邮票，给我当书签。",
        "轮到你坐邮局的高凳子啦。|我在底下等着，|专接那些不小心掉下的信。",
        "咱们给地板铺上软毯，|脚步声就会变成悄悄话。|你走三步，我答三步。",
        "十二枚邮票贴满了屋顶，|咱们的纸箱要是飞起来，|你最想让它落在哪儿？",
    ),
}

_DOG_TO_PERSON = {
    "sun": (
        "请把阳光折进口袋。|等你想散步的时候，|拿出来就是一条金色小路。",
        "想借你一小块阳光，|我用鼻尖把它拱圆了，|就可以陪你玩接球。",
        "我把阳光抖成小碎点，|陪你走一段路，|好让你的鞋尖一路发亮。",
    ),
    "seat": (
        "谢谢你留的座位。|我想把下巴放在你膝上，|听你讲一件今天的小事。",
        "我喜欢离你近的那一边。|这样你不用伸长胳膊，|就能摸到我的耳朵。",
        "说好了，咱们就坐一会儿。|什么都不用说，|我来用尾巴给你扇风。",
    ),
    "dream": (
        "想梦见你扔出一颗星星。|我一定把它叼回来，|轻轻放在你枕边。",
        "我想梦见一条长长的街，|每扇门打开的时候，|都能看见你朝我挥手。",
        "梦里你也有一对垂耳朵。|我们跑过草地的时候，|四只小翅膀一起飞。",
    ),
    "note": (
        "请在信封上画一扇小门。|等你轻轻敲两下，|我就用尾巴答三下。",
        "我的字写得有点挤，|因为想在纸上腾点地方，|让你也能坐在我旁边。",
        "我把这封信叠成一只小狗，|放在桌上，风一过，|它就能替我冲你摇尾巴。",
    ),
    "month": (
        "想和你走一条没走过的路。|第一站就选你家门口吧，|咱们慢慢系好鞋带再出发。",
        "出门碰到第一棵树时，|你看树梢，我闻树根，|等会儿交换各自的小发现。",
        "如果路边有一朵小花，|我会蹲得低一点，|好让你拍到花和我的鼻尖。",
        "雨天也能散步。|你撑一把大伞，我走里面，|咱俩一起数地上有几个天。",
        "想借你的一只耳朵，|听听拐角那辆脚踏车，|是不是又叮叮地笑了。",
        "要是今天已经走得够远，|我们就在长椅这儿歇歇，|我把最软的耳朵借你靠。",
        "想挑一条树荫多的路，|一块亮，一块暗，|你走两步我就跳一格。",
        "黄昏的影子拉得好长，|我想跑到前面去，|踩一踩你影子的鞋尖。",
        "风把落叶吹得满地跑。|我想挑一片最大的，|给你当这趟散步的车票。",
        "如果路灯一盏盏亮起来，|咱们就从头数到尾，|看哪盏最像一颗小橘子。",
        "回去的路上别急着走，|我想记住你脚步的节拍，|下次隔老远就能认出你。",
        "这段路走了十二封信。|谢谢你肯停下来，|陪我闻一朵小小的花。",
    ),
}

_DOG_TO_PET = {
    "sun": (
        "把那一小块阳光抛过来！|我用鼻尖顶给你，|看谁先把太阳逗笑。",
        "要不要把影子也叫上？|你和我在阳光里跑，|它们俩就有伴儿了。",
        "咱们把阳光切成小方块，|你跳一格，我跳一格，|最后一格留着并排躺。",
    ),
    "seat": (
        "我带来一根长树枝，|你衔一头，我衔一头，|咱们并排走回去。",
        "咱们挨得近一点吧，|我把一只耳朵搭在你肩上，|你把尾巴搭在我背上。",
        "我先把最软的垫子铺好，|你试试左边，我试试右边，|再换过来多睡一小觉。",
    ),
    "dream": (
        "梦里有条闻不完的小路。|你负责找好闻的叶子，|我负责记住回家的方向。",
        "想梦见你我变成两朵云，|风一吹，耳朵就竖起来，|咱们就能跑遍整个天空。",
        "梦见一只滚得慢慢的球，|我们肩并肩追上它，|同时把鼻子凑过去。",
    ),
    "note": (
        "咱俩约一个小暗号吧。|我轻轻跺两下前爪，|你回我一下尾巴就好。",
        "这封信请用鼻尖拆开，|我在信纸的背面，|藏了一整片想象的草地。",
        "想把回信绕在树枝上，|你叼住一端轻轻一拉，|我就往你那边跑。",
    ),
    "month": (
        "咱们组一支闻风小队吧。|你来当队长，我跟在旁边，|第一站去找草地的味道。",
        "队长，你闻到春天了吗？|我猜是泥土加一点点青草，|还要加上你跑过来的风。",
        "这次咱俩分头找花香。|你从篱笆那头出发，|鼻子碰到鼻子时就集合。",
        "雨后的小水坑像面镜子。|咱俩低下头，看看水里的|那两个家伙会不会摇尾巴。",
        "小队想添一面旗子，|我提议用一片大叶子。|你愿不愿意举第一程？",
        "要是今天没什么风，|咱俩就用力甩甩耳朵，|给对方扇一阵小凉风。",
        "听说云朵有晒过的味道。|咱们各找一片树荫躺下，|等它自己飘过来吧。",
        "今晚小队想去看星星，|你负责看天空，我负责看你，|等星星落进你的眼睛。",
        "想请你来当嗅觉裁判。|一片叶子藏进十片叶子里，|你能找出我挑的那片吗？",
        "走到岔路口，咱们换个班。|你跟着我的脚印走，|数到十我就回头找你。",
        "风大时咱们挨着走。|我的耳朵替你挡一边，|你的耳朵替我挡另一边。",
        "十二封信装满了小队的背包。|我最喜欢的味道，|是咱俩跑过同一片草地的风。",
    ),
}

_VOICES = {
    ("cat", False): _CAT_TO_PERSON,
    ("cat", True): _CAT_TO_PET,
    ("dog", False): _DOG_TO_PERSON,
    ("dog", True): _DOG_TO_PET,
}


# Each English turn follows the same story as the corresponding Chinese turn.
_EN_CAT_TO_PERSON = {
    "sun": (
        "Open the curtains a paw’s width.|Hold your hand in the light.|My shadow fits in your palm.",
        "The sun made us a pancake.|I measured it with my whiskers.|The warmer half is yours.",
        "Hold that bit of sun still.|Let me step on it gently.|A paw print, just for you.",
    ),
    "seat": (
        "Thanks for saving me a seat.|I’ll curl up like a comma|while you read the day away.",
        "I only need a tiny corner.|Just enough to let my tail|draw a circle on your hand.",
        "You read and I’ll nap.|Each time you turn a page,|I’ll open one eye.",
    ),
    "dream": (
        "I’d like to dream of a big book.|Whichever page you turn to,|that’s where I’ll be lying.",
        "I’ll dream you have whiskers.|One breeze and we’ll both know|where the flowers are blooming.",
        "A tiny post office in my dreams!|From my seat by the window,|I’ll stamp your mail with a paw.",
    ),
    "note": (
        "I tucked a whisker in here.|Next time you turn this page,|it’ll tickle your palm.",
        "See that space in the margin?|Just room to rest my chin|and sit with you a while.",
        "My name came out crooked.|I tried to write the last letter|with the tip of my tail.",
    ),
    "month": (
        "Let’s be window neighbours.|If you see a sparrow today,|that’s my hello.",
        "I drew you a window.|There’s a pot on the sill.|What colour shall we plant?",
        "When that flower opens,|I’ll put my nose right in.|You count the sneezes.",
        "Quick, pick a raindrop!|Let’s see whose drop reaches|the windowsill first.",
        "Pick a colour from the rainbow.|I’ll pull out one thread|and wind it round your pencil.",
        "Tired of writing? Open your hand.|Imagine a little warm paw|resting there for a while.",
        "If a cool breeze comes tonight,|leave the window open a crack.|My purr can squeeze through.",
        "Let’s share a cloud for a pillow,|one at each end of the sill.|Who’ll wake up fluffier?",
        "I hid a leaf in this letter.|Can’t see it? Picture it twirling|down onto your shoulder.",
        "I like it when dusk comes early.|The glass turns into a mirror.|Let’s practise our slow blinks.",
        "Here’s a ball of yarn.|Each turn around your fingers|brings a little warmth back.",
        "Twelve letters make a window.|Each pane holds a moment of us.|Where would you linger?",
    ),
}

_EN_CAT_TO_PET = {
    "sun": (
        "You take the east. I’ll lie west.|When our shadows meet on the sill,|that’s a high five.",
        "Split that beam into two fish.|You chase left, I’ll chase right.|Watch out for the chair legs!",
        "The sun has room for two paws.|Your left paw, my right paw.|Then we swap.",
    ),
    "seat": (
        "I’ll bring a cardboard box.|You sit left, I’ll sit right.|Both tails hang out.",
        "Move our seat to the window?|With two pairs of ears,|we can hear where the wind goes.",
        "I turn a circle before I sit.|You turn one too. Look at us,|two little dots side by side.",
    ),
    "dream": (
        "A crescent moon apiece!|Let’s row along the rooftops|and see if stars are ticklish.",
        "I’ll dream of a cardboard tunnel.|Start at the other end.|We’ll touch noses in the middle.",
        "Let’s dream of matching tails,|one for you and one for me.|Who’ll chase the wrong one first?",
    ),
    "note": (
        "My paw’s on one corner.|Hold down the other, please,|or the wind will steal my name.",
        "One line here is invisible.|Put your nose next to mine|and you can sniff out my hello.",
        "I rolled this up with my tail.|If it springs out at you,|that’s me pouncing for a hug.",
    ),
    "month": (
        "A post office in our box!|You choose the sign.|I’ll cut a round little window.",
        "What shall we use for a bell?|I’d hang a dry leaf by the door.|One tap and it rustles.",
        "Put your paw print next to mine.|Big or small, together they make|our own postmark.",
        "When rain taps our cardboard roof,|let’s tap back on the floor.|One reply for every drop.",
        "Let’s leave a slot for the wind.|It only has to whisper once|to reach both pairs of ears.",
        "I’m drawing a map for our mail.|How many steps from your nap spot|to my cardboard box?",
        "Let’s take the slow train.|We’ll stretch out on cushions|and watch the shadows pass.",
        "If we sent mail from the moon,|we’d fold letters into boats|and sail them down the Milky Way.",
        "Let’s ask a tree for a nice leaf.|You can use it as a stamp,|then I’ll use it as a bookmark.",
        "Your turn on the high stool!|I’ll wait underneath and catch|any letters that slip away.",
        "A rug turns steps into whispers.|You take three little steps.|I’ll answer with three of mine.",
        "Twelve stamps cover our roof.|If our box took flight,|where would you like to land?",
    ),
}

_EN_DOG_TO_PERSON = {
    "sun": (
        "Fold the sun into your pocket.|When you feel like a walk,|unfold a golden path.",
        "Lend me a patch of sunshine.|I’ll nudge it round with my nose.|Now we can play fetch!",
        "I’ll shake the sun into specks|and walk beside you so your shoes|sparkle all the way.",
    ),
    "seat": (
        "Thanks for saving me a seat.|Let me rest my chin on your knee.|Tell me a little about today.",
        "I like the end closest to you.|That way you can scratch my ears|without having to reach.",
        "Let’s sit quietly for a bit.|You don’t have to say a word.|I’ll fan you with my tail.",
    ),
    "dream": (
        "I’ll dream you toss a star.|I’ll fetch it and set it gently|beside your pillow.",
        "In my dream, there’s a long street|and behind every door that opens,|you’re there waving.",
        "I’ll dream you have floppy ears.|As we race across the grass,|four little wings take flight.",
    ),
    "note": (
        "Draw a door on this envelope.|Knock softly twice.|I’ll thump my tail three times.",
        "I squeezed my words together|to leave room on the page|for you to sit beside me.",
        "I folded this into a paper pup.|Set it on your desk. One breeze|and it’ll wag its tail for me.",
    ),
    "month": (
        "Let’s try a new path today.|We’ll start at your doorstep.|Take your time tying your shoes.",
        "At the first tree, you look up.|I’ll sniff around the roots.|Then we’ll trade discoveries.",
        "If we find a flower by the road,|I’ll crouch down so you can fit|my nose and the petals in a shot.",
        "Rain? We can share an umbrella.|Let’s count how many skies|we find in the puddles.",
        "Can I borrow one of your ears?|That bike around the corner…|is its bell giggling again?",
        "Walked far enough today?|Let’s take this bench.|Lean on my softest ear.",
        "Pick a path with dappled shade.|For every two steps you take,|I’ll hop to the next patch of sun.",
        "Our shadows stretch at dusk.|I’ll run ahead to see if I can|step on your shadow’s toes.",
        "Leaves are racing in the wind.|I’ll catch the biggest one.|It’s your ticket for this walk.",
        "As the streetlights come on,|let’s count them and see which|looks most like a little orange.",
        "Let’s take our time going home.|I’m learning your footsteps|so I’ll know you from far away.",
        "This walk took twelve letters.|Thanks for stopping with me|to sniff one tiny flower.",
    ),
}

_EN_DOG_TO_PET = {
    "sun": (
        "Toss that bit of sun my way!|I’ll nose it back to you.|Who can make the sun laugh first?",
        "Shall we invite our shadows?|If we run together in the sun,|they’ll have company too.",
        "Let’s cut the sun into squares.|One hop each. Save the last one|for a nap side by side.",
    ),
    "seat": (
        "I’ll bring a long stick.|An end for each of us.|We can walk back side by side.",
        "Come sit a little closer.|My ear can rest on your shoulder|and your tail on my back.",
        "I’ve picked the softest cushion.|You try left, I’ll try right.|Then we swap for one more nap.",
    ),
    "dream": (
        "A trail of endless smells!|You find the best leaves to sniff.|I’ll remember the way home.",
        "Let’s dream we’re two clouds.|One gust will prick up our ears|and we’ll race across the sky.",
        "I’ll dream of a slow rolling ball.|We’ll catch it side by side,|both noses touching it at once.",
    ),
    "note": (
        "Let’s make up a secret code.|I’ll tap twice with my front paw.|You give one wag in reply.",
        "Open this with your nose.|On the back I’ve hidden|a whole imaginary meadow.",
        "I’ll wrap this round a stick.|Give one end a little tug.|I’ll come running your way.",
    ),
    "month": (
        "Let’s be a team of sniffers.|You lead, I’ll trot beside you.|First up, the scent of grass.",
        "Captain, can you smell spring?|A little mud, a little grass,|the breeze as you race over.",
        "Let’s sniff for flowers together.|Start at your end of the fence.|Meet me nose to nose.",
        "That puddle looks like a mirror.|Let’s peek in and see if those two|wag their tails back at us.",
        "Our team could use a flag.|How about one big leaf?|Will you carry it first?",
        "If the air is still today,|let’s flap our ears extra hard|to make a breeze for each other.",
        "I hear clouds smell of sunshine.|Let’s each find a shady spot|and wait for one to drift past.",
        "Tonight you watch the stars.|I’ll watch you until I see them|land in your eyes.",
        "A test for your clever nose!|I hid one leaf among ten others.|Can you find the one I picked?",
        "Let’s trade places at the fork.|Follow my tracks for ten steps.|Then I’ll turn and look for you.",
        "Walk close when the wind blows.|My ear will shield one side,|yours will shield the other.",
        "Twelve letters fill our backpack.|My favourite scent? The wind|as we race through the same grass.",
    ),
}

_EN_VOICES = {
    ("cat", False): _EN_CAT_TO_PERSON,
    ("cat", True): _EN_CAT_TO_PET,
    ("dog", False): _EN_DOG_TO_PERSON,
    ("dog", True): _EN_DOG_TO_PET,
}


def _pick(voices, species: str, owner: bool, topic: str, cycle: int) -> list[str]:
    """Keep the topic index and validation identical across language switches."""
    if (species not in ("cat", "dog") or type(owner) is not bool
            or type(cycle) is not int or cycle < 0):
        raise ValueError("Invalid letter context")
    voice = voices[species, owner]
    if not isinstance(topic, str) or topic not in voice:
        raise ValueError("Unknown letter topic")
    options = voice[topic]
    return options[cycle % len(options)].split("|")


def reply(species: str, owner: bool, topic: str, cycle: int) -> list[str]:
    """Return the three Chinese lines of the requested turn."""
    return _pick(_VOICES, species, owner, topic, cycle)


def reply_en(species: str, owner: bool, topic: str, cycle: int) -> list[str]:
    """Return the three English lines of the requested turn."""
    return _pick(_EN_VOICES, species, owner, topic, cycle)
