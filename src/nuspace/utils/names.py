"""Generated names: ``adjective-noun-xxxx``, eg ``quiet-breeze-k3Xa``.

Two word lists kept in code, about 1k each: short, common, lowercase ascii
words. No color words among the adjectives: the tail is the color. The tail
is 4 base62 chars, random, and decodes to a color (:func:`color_of`) the UI
can show as a dot or a default accent.

- :func:`generated_name`: a fresh name, as a nu term. Plain nu on ``nustd.random``.
- :func:`color_of`: the color a name's tail decodes to, ``#rrggbb``.
"""

from __future__ import annotations

import nu
from nustd.random import choice


__all__ = [
    "ADJECTIVES",
    "BASE62",
    "NAME_TRIES",
    "NOUNS",
    "TAIL_LEN",
    "color_of",
    "generated_name",
]


#: The tail's alphabet, in value order: ``0`` is 0, ``z`` is 61.
BASE62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"

#: Chars in a tail: 62**4, 14,776,336 values.
TAIL_LEN = 4

_TAILS = len(BASE62) ** TAIL_LEN

#: Tries at a free name before giving up. With about 10**13 names, more than one is rare.
NAME_TRIES = 5

#: Moods, textures, qualities. No color words.
ADJECTIVES = tuple(
    """
abiding able absolute abundant academic accurate acoustic active adaptive adept adorable
advanced aerial affable agile aglow airborne airy alert alive alpine amazing ambient amiable
amicable ample amused amusing ancient angelic animated antique apparent apt arcane arctic
ardent aromatic artful assured astral astute atomic audible august auroral autumnal avian avid
awake aware awesome balanced balmy bashful basic beaming beloved benign big blazing blessed
blissful blithe blooming blowy bold bonny bookish boreal bouncy brainy brave breathy breezy
brief bright brimming brisk bristly broad brushed bubbling bubbly bucolic budding buoyant busy
buttery buzzing calm calming candid candied canny capable carefree careful caring caroling
carved casual central certain chalky charmed charming chatty cheeky cheerful cheery cherubic
chewy chief chill chiming chipper chirpy choice chosen chummy chunky circular civic civil
classy clean clear clearing clement clever climbing cloaked close cloudy coastal cobbled coiled
colossal comely comfy comic comical common compact complete composed concise content cool
cooling copious cordial corking cosmic cosmical cosy cottony courtly cozy crackly crafty
crested cresting crinkly crisp crispy crooning crowned crucial crumbly crunchy crystal cuddly
cultured curious curled curling curly curved cushy cute cyclic dainty dancing dandy dapper
dappled daring darling dashing dawning dazzling dear decent decisive deep deft deluxe devoted
dewy diligent dimpled direct discreet distant distinct divine diving docile domestic dormant
dotted double downy dreaming dreamy drifting driven droll drowsy dry dual dulcet dusty dutiful
dynamic eager early earnest earthy easeful eastern easy echoing elastic elated electric elegant
elfin elfish elite elusive emerging eminent endless enduring enormous epic equal ethereal even
exact exalted excited exciting expert fabled fabulous fair fairy faithful famed famous fanciful
fancy fast fearless feathery feisty fernlike fertile fervent festive fetching fierce fiery
filmy final fine firm first fit fitting fizzing fizzy flaky flashy flecked fleecy fleet
fleeting flexible flinty floating floral flowery flowing fluent fluffy fluid fluttery fluvial
flying foamy focal focused foggy folded folksy fond forged formal fragrant frank free fresh
friendly frilly frisky frosted frosty frothy frugal fruity full funky funny furry fuzzy gainful
gallant genial gentle genuine ghostly giant giddy gifted gingerly glacial glad gladsome glassy
glazed gleaming gleeful gliding glimmery glinting glittery global glorious glossy glowing glowy
good goodly gossamer graceful gracious grainy grand granular grassy grateful gravelly great
gripping gritty groovy grounded growing grown guiding gusty gutsy halcyon hale hallowed
handsome handy happy hardy harmless harmonic hazy heady healthy hearty heathery heavenly
heedful hefty helical helpful herbal heroic hidden hilly holistic hollow homely homey honest
honeyed hopeful hopping hovering huge humble humid humming hushed husky hymnal iconic icy ideal
idyllic immense immortal inner inspired instant intent intrepid inviting jammy jaunty jazzy
jeweled jiggly jingling jocular jolly jovial jovian joyful joyous jubilant juicy jumbo jumping
jumpy junior just keen kind kindly kinetic kingly knitted knotty known kooky lacy lakeside
lamplit large lasting lateral laughing lavish lawful layered leading leafy lean leaping learned
legible lenient level likely lilting limber limpid linear linen liquid literate lithe little
lively living loamy local lofty long looming loopy lordly lovely loving loyal lucent lucid
lucky lulling luminous lunar lush lustrous lyric lyrical magic magnetic main majestic major
mannerly marbled marine maritime massive mature meadowy measured mellow melodic merciful merry
mesmeric metric middle mighty mild minimal mirrored mirthful misty mobile modern modest modular
monthly moonlike moonlit mosaic mossy motley mottled mounted moving muffled musical muted
mystic mythic natural nautical nearby neat nebular nested nestled neutral new newborn nice
nifty nightly nimble noble normal northern notable noted novel nubby nurtured oaken obvious
oceanic offbeat okay olden open optimal orbital orchard orderly organic original ornate outdoor
outer outward pacific painted paired palatial papery parallel pastoral patient peaceful peaked
pebbled pebbly pensive peppered peppy perfect perfumed perky petaled petite pillowy piney
piping pithy pivotal placid plain playful pleasant pliable plucky plumed plush poetic pointed
poised polar polished polite popular posh potent praised precious precise premium pretty
prickly primal primary prime princely pristine prized prolific prompt proper proud prudent
puffy pulsing punchy pure quaint quick quiet quilled quilted quirky radiant rainy rambling
rapid rare rational ready real recent refined regal regular relaxed reliable remote resolute
restful rhythmic rich right ringing ripe rippled rippling risen rising ritual roaming roaring
robust rocking rocky rolling roomy rooted round rounded roving royal ruffled rugged rumbly
rural rushing rustic rustling sacred safe sailing saintly salient salty sassy satin savory
savvy scenic scented scrappy sculpted seaside seasonal secret secure seeded seeking seemly
select sensible serene serious settled shadowy shady shaggy shared sharp sheer shimmery shining
shiny short showy shy sidereal silent silken silky simple sincere singing single sizable
sizzling sketched skilled skyward sleek sleeping sleepy slender slick slim slow small smart
smiley smiling smooth snappy snoozy snowy snug soaring sober social soft solar solemn solid
sonic soothing sound southern spacious spangled sparkly sparky speckled speedy spicy spiffy
spiraled spirited splendid sporty spotted springy spry squishy stable starlike starlit starry
stately steady steamy steep stellar still stirring stitched stoic stony storied stormy stout
striking striped strong studious stunning sturdy stylish suave sublime subtle sugary summery
sunbaked sundry sunlit sunny super superb superior supple supreme sure surging svelte swanky
swaying sweet swift swirling sylvan tactful tactile talented tall tame tangy tasteful tasty
taut teeming tender textured thankful thermal thorough threaded thrifty thriving thundery tidal
tidy timbered timeless timely tinkling tiny tireless titanic toasted toasty tonal top topical
tough touring towering trailing tranquil trekking trendy trim tropical trotting true trusty
truthful tufted tufty tumbling tuned tuneful twilight twin twined twinkly twirling typical
ultimate unafraid unbroken undying unfussy unique united untamed upbeat uplifted upright upward
urban useful usual utmost valiant valid valorous vast vaulted velvet velvety vernal versed
vibrant vigilant vined vintage visible visual vital vivid vocal volcanic voyaging wacky wakeful
waking walking warm watery wavy waxy wealthy wee weekly welcome western whirling whispery whole
wild willing willowy winding windward windy winged winning winsome wintery wintry wiry wise
wispy wistful witty wonky wooded wooden woodland woolly worthy woven yearly yonder young
youthful yummy zany zealous zen zestful zesty zigzag zingy zippy
""".split()
)

#: Nature and everyday things.
NOUNS = tuple(
    """
abacus acorn acre adobe agate airship album alcove alder algae alley almond aloe alpaca amber
amulet anchor anemone ant antler apple apricot apron aqueduct arbor arcade arch arrow aspen
aster atlas atoll attic aurora autumn avenue avocado awning axle badger bagel bagpipe baguette
bakery balcony bale ball ballad balloon bamboo banana bandana banjo banner banyan barge barley
barn barnacle barrel basalt basil basin basket baton bay bayleaf bayou beach beacon bead beagle
beam bean beanbag bear bee beech beet bell bench beret berry bicycle birch bird biscuit bison
blanket blaze blender blimp blizzard bloom blossom boa boat bobbin bobcat bonfire bongo bonsai
book bookend boot bottle bough boulder bouquet bow bowl boxwood bramble branch brazier bread
breeze brick bridge brioche brook broom broth brownie bubble bucket buckle bud buffalo buggy
bugle bulb bun bundle bungalow bunny buoy burlap burrow butte butter button cabana cabin cactus
caddy cairn cake calf calico camel camellia camera camp canal canary candle canoe canopy
canteen canvas canyon cape caper capybara caramel caravan cardigan cardinal cargo carob
carousel carpet carrot cart cascade cashew cask castle cat catfish catkin cauldron cavern cedar
celery cello chair chalet chalk chapel charcoal chard charm cheese cheetah chess chestnut
chickpea chime chimney chip chipmunk chive chowder chutney cicada cider cinnamon circle citadel
citrus city clam clarinet clay cliff cloak clock clog cloud clover coast cobble cocoa coconut
coffee collie comb comet compass conch condor cone cookie coop copper coracle coral cord cornet
cosmos cottage cotton couch cove coyote crab cradle crag crane crate crater crayon creek
crescent crest cricket croquet crouton crow crown crumb crumpet cub cuckoo cumin cumulus cup
cupcake currant curtain cushion cypress dahlia daisy dale dawn daybreak deer delta desert desk
dew dinghy dingo dipper ditty dock dolphin dome donkey door dormouse dory dove drift drizzle
drum duck dumpling dune dusk eagle earth easel echo eddy eel egg eggplant egret elbow elk elm
ember embers emerald emu envelope estuary fable falcon falls fawn feather fennel fern ferret
ferry fiddle field fiesta fig figurine finch fir fire firefly fireside fjord flag flagon flame
flannel flapjack flask flax fleece flint flock floret flower flurry flute foal fog foghorn
folio footpath forest forge fork fossil fountain fox fresco frigate fritter frog frost fudge
galaxy galleon gannet garden garlic garnet gazebo gazelle gecko gelato gem geyser gherkin
ginger gingham gingko giraffe glacier glade glen glider globe glove glow goat goblet goldfish
gondola goose gopher gorge gosling gourd grain granite granola grape grass gravel gravy griddle
grotto grouse grove guava guitar gull gumbo gumdrop gust hail hamlet hammock hamster harbor
hare harp harvest hat hatch haven hawk hay hazel hazelnut headland hearth heath heather hedge
hedgehog helmet herb heron hibiscus highland hill hilltop hippo hive hobby holly honey honeybee
hoof horizon horse hummus hut hyacinth ibex iceberg icicle igloo iguana impala ingot inkwell
inlet iris island ivy jacket jaguar jam jar jasmine jay jelly jetty jewel jigsaw jonquil
journal jug jungle juniper kale kangaroo kayak kazoo keel kelp kernel kestrel kettle key kiln
kingfish kipper kitchen kite kitten kiwi knapsack knoll koala kumquat lacewing ladder ladle
ladybug lagoon lake lamb lamp lantern lapwing larch lark larkspur lasso latch lattice laurel
lava lavender lawn leaf ledge ledger legume lemon lemur lentil letter lettuce levee lichen
lilac lily lime limpet linden lintel lion lizard llama loaf lobster locket lodge loft loom
lotus lupine lute lynx lyre macaw mackerel magnet magpie maize mallard mallet manatee mandolin
mango mangrove manor mantle map maple marble marigold marimba market marmot marsh marten meadow
meerkat melody melon mesa meteor mill millet minnow mint mirror mist mistral mitten moat mocha
mole monarch mongoose monsoon moon moorland moose morel mortar moss moth mountain mouse muesli
muffin mug mulberry mule mushroom muslin mussel mustang myrtle napkin narwhal nautilus nebula
nectar needle nest nettle newt nickel nightjar nimbus noodle nook notebook nougat nugget nutmeg
nutshell oak oar oasis oat ocean ocelot octopus okra olive omelet onion opal orbit orca orchid
origami oriole osprey otter ottoman outpost owl oyster paddle paddock paella pagoda pail
palette palm pampas pancake panda pansy panther papaya paper paprika parasol parcel parka
parrot parsley parsnip pasta pastry pasture path patio pavilion peach peacock peak peanut pear
pearl pebble pecan pelican pencil penguin pennant peony pepper perch pesto petal petrel
pheasant piano pickle pier pigeon pillow pine pinecone pinwheel pipit pitcher pixel pizza
planet plank plaza plover plum pocket polenta pollen pomelo poncho pond pony popcorn poppy
porch porridge portico possum postcard potato potion pottery prairie prawn pretzel primrose
prism pudding puffball puffin pullover puma pumpkin puppy quail quarry quartz quasar quill
quilt quince quokka rabbit raccoon radish raft rafter ragtime rain rainbow raisin rake ranch
rapids raptor raven ravine ravioli redwood reed reef reindeer relish ribbon ridge ripple
risotto river rivulet road robin rock rocket roof rook root rope rose rosemary rotunda rowan
rowboat ruby rudder rug rye sachet saddle saffron sage sail sailboat salmon salsa sampan sand
sandal sandbar sapling sardine sash satchel saucer sauna savanna scallop scarf schooner scone
scooter scroll sea seagull seahorse seal sedge seed sequoia sesame shadow shallot shamrock
shawl shell shelter sherbet shingle shoal shore shovel shrimp shrub sierra silk silo sketch
skiff sky skylark skyline slate sled sleigh slipper sloop sloth smock snail snow snowdrop soap
sock sofa sonnet sorbet sorrel soup spaniel sparrow spice spinach spindle spire spoon sprig
spring sprout spruce spyglass squall squash squid squirrel star starfish starling steam stencil
steppe stew stile stone stork storm stream streamer street summit sun sundial sunrise sunset
swallow swan sweater swing sycamore syrup tabby table tadpole taffy talon tamarind tambour
tapestry tapir tarragon tartan tea teacup teal teapot temple tent terrace terrier thicket
thimble thistle thrush thunder thyme tide tiger tile timber tinder toad toast toboggan toffee
tomato topaz torch tortoise toucan towel tower trail train trawler tree trellis trinket trolley
trombone trout trowel truffle tuba tugboat tulip tumbler tundra turbine turnip turtle tuxedo
twig twine typhoon ukulele umbrella urchin vale valley vanilla vapor vase veranda vessel
viaduct village vine violet violin vireo vista volcano vole voyage wafer waffle wagon wallaby
walnut walrus wand warbler wasabi wave wedge well whale wheat wheel whippet whirl whisk whistle
wicker willow wind windmill window wing winter wisp wisteria wolf wombat wood wool workshop
wreath wren yacht yak yam yarn yarrow yew yodel yogurt yucca zebra zenith zephyr zest zinnia
zither
""".split()
)


def generated_name() -> nu.Str:
    """A fresh ``adjective-noun-xxxx`` name, drawn each time it evaluates. Not checked for clashes."""
    tail = nu.Str(choice(BASE62))
    for _ in range(TAIL_LEN - 1):
        tail = tail + nu.Str(choice(BASE62))
    return nu.Str(choice(ADJECTIVES)) + "-" + nu.Str(choice(NOUNS)) + "-" + tail


def color_of(name: str) -> str:
    """The color ``name``'s tail decodes to, ``#rrggbb``.

    The tail's base62 value, 0 to 62**4 - 1, scaled into 24-bit RGB:
    ``0000`` is ``#000000``, ``zzzz`` is ``#ffffff``.

    Raises:
        ValueError: The name does not end in a base62 tail.
    """
    tail = name[-TAIL_LEN:]
    if len(tail) != TAIL_LEN or any(c not in BASE62 for c in tail):
        msg = f"name {name!r} has no base62 tail"
        raise ValueError(msg)
    value = 0
    for c in tail:
        value = value * len(BASE62) + BASE62.index(c)
    return f"#{value * 0xFFFFFF // (_TAILS - 1):06x}"
