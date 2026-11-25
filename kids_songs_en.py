"""Original English kids songs for Kids Family (written for this channel).

Same shape as kids_songs.py: 3 verses x 4 lines + a 4-line chorus. Lines are
kept to roughly 6-11 syllables so they fit two bars. Every word must exist in
CMUdict or kids_sing._EXTRA_EN (checked by kids_check_songs.py).
"""

def _s(i, title, theme, bpm, root, verses, chorus):
    return {"id": i, "title": title, "theme": theme, "bpm": bpm, "root": root, "verses": verses, "chorus": chorus, "lang": "en"}


SONGS_EN = [
    _s("good-morning-sun", "Good Morning Sun", "sunrise", 100, 60, [
        ["The sun is peeking through my window", "It paints my room a golden glow", "I stretch my arms up to the sky", "And wave the sleepy night goodbye"],
        ["I wash my face and brush my hair", "I find my socks and shoes to wear", "A yummy breakfast on my plate", "A brand new day is going to be great"],
        ["Kiki and Naila call my name", "Syssi is ready for a game", "We run outside into the light", "The morning feels so warm and bright"],
    ], ["Good morning sun hello hello", "Wake up wake up and off we go", "Clap your hands and stomp your feet", "Every morning is a treat"]),
    _s("brush-brush-teeth", "Brush Brush Teeth", "bubbles", 104, 62, [
        ["Squeeze a little toothpaste on", "A tiny dot the size of a pea", "Up and down and round we go", "Our teeth are clean as clean can be"],
        ["Brush the front and brush the back", "Brush the top where the food can hide", "Count to ten and then again", "Then give a smile so big and wide"],
        ["Swish the water spit it out", "Rinse the brush and put it away", "Shiny teeth are happy teeth", "Twice we brush them every day"],
    ], ["Brush brush brush your teeth", "Top and bottom side to side", "Brush brush brush your teeth", "Show your sparkly smile with pride"]),
    _s("wash-my-hands", "Wash My Hands", "bubbles", 108, 60, [
        ["Turn the tap and wet my hands", "Rub the soap until it foams", "Bubbles here and bubbles there", "Bubbles on my fingers and thumbs"],
        ["Scrub the backs and scrub the palms", "Between my fingers one by one", "Sing this song from start to end", "And then my washing job is done"],
        ["Rinse the bubbles down the drain", "Shake them gently dry them too", "Clean hands help us stay so well", "That is what we always do"],
    ], ["Wash wash wash my hands", "Bubbles bubbles everywhere", "Wash wash wash my hands", "Clean and fresh with love and care"]),
    _s("rainbow-colors", "Rainbow Colors", "rainbow", 96, 59, [
        ["Red is for a juicy apple", "Orange is a carrot crunch", "Yellow is the sunny sunshine", "Green is lettuce in my lunch"],
        ["Blue is for the sky above us", "Purple grapes so sweet to eat", "All the colors in the rainbow", "Make our world a happy treat"],
        ["Kiki paints a big red circle", "Naila paints the sky so blue", "Syssi paints a yellow flower", "Now it is your turn to paint too"],
    ], ["Rainbow rainbow in the sky", "Colors shining way up high", "Red and orange yellow green", "Blue and purple in between"]),
    _s("counting-stars", "Counting Stars", "night", 84, 57, [
        ["When the moon is shining bright", "Little stars come out at night", "Let us count them one by one", "Counting stars is so much fun"],
        ["One two three they twinkle high", "Four five six across the sky", "Seven eight they shine and glow", "Nine and ten all in a row"],
        ["Syssi yawns and rubs her eyes", "Naila hugs her teddy tight", "Kiki whispers soft and slow", "Close your eyes and say good night"],
    ], ["Counting stars up in the sky", "Shining shining way up high", "One to ten and then once more", "Counting stars till we snore"]),
    _s("little-bus", "Our Little Bus", "city", 110, 60, [
        ["Our little bus is red and round", "It drives us all around the town", "Past the shops and past the park", "We will be home before it is dark"],
        ["The driver smiles and waves hello", "Hop aboard and here we go", "Find a seat and buckle in", "Our happy journey can begin"],
        ["Stop and go at every light", "Green means go and red means wait", "Look both ways and hold a hand", "Our little trip is really great"],
    ], ["Beep beep goes the bus", "Riding riding all of us", "Beep beep down the street", "Bouncing to the happy beat"]),
    _s("farm-friends", "Farm Friends", "meadow", 104, 60, [
        ["On the farm the cow says moo", "In the barn the horse says neigh", "In the mud the pig says oink", "They all come out to play all day"],
        ["The sheep says baa upon the hill", "The duck says quack beside the pond", "The rooster crows a morning song", "His voice is loud and very strong"],
        ["Kiki feeds the hungry goats", "Naila gives the cow some hay", "Syssi says hello to hens", "What a lovely farming day"],
    ], ["Farm friends farm friends", "Sing with us today", "Moo and baa and oink and quack", "Farm friends come and play"]),
    _s("splash-splash", "Splash Splash Bath Time", "bubbles", 112, 62, [
        ["Fill the tub with water warm", "Add some bubbles soft and white", "Climb in slowly one two three", "Bath time is a great delight"],
        ["Rubber duck goes for a swim", "Little boat goes round and round", "Splash the water not too much", "Keep the bubbles off the ground"],
        ["Wash my tummy wash my toes", "Wash behind my little ears", "Rinse my hair and close my eyes", "Wrap a towel when it clears"],
    ], ["Splash splash bath time", "Bubbles on my nose", "Splash splash bath time", "Clean from head to toes"]),
    _s("yummy-veggies", "Yummy Veggies", "garden", 100, 59, [
        ["Carrots crunchy carrots sweet", "Orange carrots good to eat", "Broccoli like little trees", "Green and yummy if you please"],
        ["Peas are rolling on my plate", "Tiny green and tasting great", "Corn is yellow corn is bright", "I can eat it every bite"],
        ["Kiki likes tomatoes red", "Naila nibbles lettuce leaves", "Syssi pecks at golden corn", "Veggies make us strong indeed"],
    ], ["Yummy yummy veggies", "Help us grow up tall", "Yummy yummy veggies", "We will eat them all"]),
    _s("rainy-day", "Rainy Day Fun", "garden", 92, 58, [
        ["Pitter patter on the roof", "Drip drop on the window pane", "Grab my boots and raincoat too", "Let us play out in the rain"],
        ["Jump into a puddle splash", "Watch the little ripples spread", "Open up my red umbrella", "Keep the rain off of my head"],
        ["Clouds are grey but we are happy", "Flowers drink the rain so sweet", "When the sun comes back again", "A rainbow will be such a treat"],
    ], ["Rain rain falling down", "Splashing all around the town", "Rain rain we do not mind", "Rainy days are fun and kind"]),
    _s("my-family", "My Family", "room", 92, 60, [
        ["Mommy gives me cozy hugs", "Daddy lifts me up so high", "Sister reads a story book", "Brother waves and says hi"],
        ["Grandma bakes some cookies warm", "Grandpa tells a funny tale", "Everybody laughs out loud", "Our love will never fail"],
        ["When I feel a little sad", "My family is always near", "They hold my hand and make me smile", "They chase away my fear"],
    ], ["I love my family", "And my family loves me", "Hugs and kisses every day", "We are happy as can be"]),
    _s("shapes-song", "Shapes All Around", "room", 104, 62, [
        ["A circle is round like a ball", "A square has four sides just the same", "A triangle has three pointy corners", "Shapes are a fun little game"],
        ["The clock on the wall is a circle", "The window is shaped like a square", "A slice of the pizza is triangle", "Shapes are found everywhere"],
        ["A star is a shape that can sparkle", "A heart is a shape full of love", "An oval is just like an egg", "Look all around and above"],
    ], ["Shapes shapes all around", "In the sky and on the ground", "Circle square and triangle", "Shapes shapes all around"]),
    _s("beach-day", "Beach Day", "sea", 108, 60, [
        ["Pack the bucket pack the spade", "Sunny hats and lots of shade", "Off we go to see the sea", "Kiki Naila Syssi and me"],
        ["Build a castle tall and grand", "Dig a tunnel in the sand", "Waves come rolling to the shore", "Tickle toes and back for more"],
        ["Find a shell so pink and small", "Toss and catch the beach ball", "Wave goodbye to the big blue sea", "What a lovely day for me"],
    ], ["Beach day beach day", "Splash and play all day", "Sun and sand and ocean blue", "Beach day fun for you"]),
    _s("dance-party", "Dance Party", "party", 120, 62, [
        ["Turn the music up so loud", "Everybody join the crowd", "Wiggle wiggle shake and spin", "Let the dancing now begin"],
        ["Hands up high and touch the sky", "Hands down low and say hello", "Jump jump jump and turn around", "Clap and stomp upon the ground"],
        ["Kiki does a funny hop", "Naila twirls and cannot stop", "Syssi flaps her little wings", "Everybody laughs and sings"],
    ], ["Dance party dance party", "Move your body to the beat", "Dance party dance party", "Shake your hands and tap your feet"]),
    _s("happy-birthday-friend", "Birthday Friend", "party", 112, 60, [
        ["Balloons are floating in the air", "Paper hats for everyone", "Today is such a special day", "My friend is turning one more one"],
        ["The cake has candles burning bright", "Make a wish and blow them out", "Everybody gives a cheer", "Yay hooray we sing and shout"],
        ["Presents wrapped with pretty bows", "Games and laughter all around", "Kiki Naila Syssi dance", "Happy music is the sound"],
    ], ["Birthday birthday friend", "Fun that will not end", "Clap your hands and shout hooray", "It is your special day"]),
    _s("please-thank-you", "Please and Thank You", "room", 96, 59, [
        ["When I want a cup of milk", "I will ask and say please", "When my friend gives me a toy", "Thank you comes out with ease"],
        ["If I bump into someone", "I say sorry right away", "When I meet a brand new friend", "I smile and say good day"],
        ["Kind words are like little gifts", "They make everybody glad", "Use them every single day", "They turn good from bad"],
    ], ["Please and thank you", "Magic words to say", "Please and thank you", "Use them every day"]),
    _s("tidy-up", "Tidy Up Time", "room", 108, 62, [
        ["Blocks go back into the box", "Dolls go sitting on the shelf", "Cars go parking in the drawer", "I can tidy by myself"],
        ["Books go standing in a row", "Crayons back into the cup", "Teddy goes upon the bed", "Now it is time to tidy up"],
        ["Kiki helps to sweep the floor", "Naila folds the blanket neat", "Syssi picks the paper up", "Now our room is clean and sweet"],
    ], ["Tidy up tidy up", "Everybody do your share", "Tidy up tidy up", "Put the toys back there"]),
    _s("five-little-fish", "Little Fish", "sea", 100, 60, [
        ["Down below the ocean waves", "Little fish swim in a line", "Blue and yellow red and green", "In the water they all shine"],
        ["One fish swims behind a rock", "One fish hides inside a shell", "One fish blows a bubble up", "Pop it goes and all is well"],
        ["Big old turtle swimming by", "Waves hello with flippers wide", "Little fish all wiggle back", "Swimming swimming side by side"],
    ], ["Swim swim little fish", "Swishing tails and making a wish", "Swim swim in the sea", "Little fish so happy and free"]),
    _s("garden-grow", "Watch It Grow", "garden", 92, 58, [
        ["Dig a little hole so deep", "Drop a seed in there to sleep", "Cover it with soil so brown", "Gently pat the earth back down"],
        ["Water it a little bit", "Sunshine warming every day", "Soon a tiny sprout will peek", "Hello little plant we say"],
        ["Leaves are growing green and wide", "A flower opens up with pride", "Kiki Naila Syssi cheer", "Our garden is so lovely here"],
    ], ["Grow grow watch it grow", "From a seed so small", "Grow grow watch it grow", "Up so green and tall"]),
    _s("doctor-visit", "Visit to the Doctor", "city", 96, 60, [
        ["Today we visit doctor kind", "She checks my ears and checks my eyes", "Listens to my thumping heart", "And tells me I am growing wise"],
        ["Open wide and say ah ah", "Stand up tall upon the scale", "Every visit keeps me well", "A healthy body will not fail"],
        ["Kiki gets a sticker star", "Naila gets a stamp of blue", "Syssi says thank you so much", "Doctors help me and you"],
    ], ["Doctor doctor thank you", "For helping me feel strong", "Doctor doctor thank you", "Let us sing a happy song"]),
    _s("weather-song", "How Is the Weather", "rainbow", 104, 60, [
        ["Look outside what do you see", "Is it sunny is it bright", "Put on shades and sunny hat", "The sun is shining warm and light"],
        ["Is it cloudy is it grey", "Is the wind blowing all around", "Hold your kite and run so fast", "Watch it flying off the ground"],
        ["Is it snowy is it cold", "Put your mittens on your hands", "Build a snowman big and round", "Winter is a land so grand"],
    ], ["How is the weather today", "Sunny cloudy windy or grey", "How is the weather today", "Every day we love to play"]),
    _s("bedtime-hug", "Bedtime Hug", "night", 80, 57, [
        ["The sky is dark the moon is out", "The birds are sleeping in their nest", "I put on my soft pajamas", "Now it is time to rest"],
        ["Mommy reads a gentle story", "Daddy tucks the blanket tight", "Teddy bear is right beside me", "Everything is calm tonight"],
        ["Kiki yawns a sleepy yawn", "Naila snuggles in her bed", "Syssi says good night to all", "Dreams are dancing in my head"],
    ], ["Bedtime hug and kiss good night", "Close your eyes and hold on tight", "Sweet dreams until the morning light", "Bedtime hug and kiss good night"]),
    _s("abc-adventure", "Letters Adventure", "room", 100, 60, [
        ["A is for an apple red", "B is for a bouncing ball", "C is for a cuddly cat", "D is for a doll so small"],
        ["E is for an elephant", "F is for a flying kite", "G is for a giraffe so tall", "H is for a hat so bright"],
        ["Letters make the words we read", "Words can make a story too", "Kiki Naila Syssi know", "Reading is a fun thing to do"],
    ], ["Letters letters let us learn", "Every letter takes a turn", "Read and sing and play along", "Learning with a happy song"]),
    _s("my-body", "Head to Toes", "sunrise", 108, 62, [
        ["I have a head up on the top", "Two eyes to see and ears to hear", "A nose to smell the flowers sweet", "A mouth that smiles from ear to ear"],
        ["I have two arms to hug my friends", "Two hands to clap and wave hello", "Ten little fingers I can count", "And wiggle them both fast and slow"],
        ["I have two legs to run and jump", "Two knees that bend when I sit down", "Two feet that tap and ten small toes", "I dance and twirl around the town"],
    ], ["Touch your head and touch your toes", "Touch your ears and touch your nose", "Move your body high and low", "Head to toes and here we go"]),
    _s("sharing-is-caring", "Sharing Is Caring", "party", 100, 59, [
        ["I have a ball and you have none", "Let us share and have some fun", "Roll it here and roll it there", "Playing is better when we share"],
        ["I have crayons pink and blue", "I can share them all with you", "Draw a house and draw a tree", "Sharing makes us happy and free"],
        ["Kiki shares his honey cake", "Naila shares her bright balloon", "Syssi shares her little drum", "We all play a happy tune"],
    ], ["Sharing is caring", "Caring is sharing", "Give a little take a little", "Friends are always sharing"]),
    _s("the-train", "Choo Choo Train", "meadow", 116, 60, [
        ["Here comes the train along the track", "With little cars all in a line", "The engine puffs a cloud of steam", "The wheels go turning all the time"],
        ["Up the hill and through the tunnel", "Over bridges by the sea", "Waving hello to the cows", "Waving hello to you and me"],
        ["Kiki is the engine driver", "Naila rings the shiny bell", "Syssi waves a little flag", "All aboard and all is well"],
    ], ["Choo choo goes the train", "Through the sunshine and the rain", "Choo choo all aboard", "Riding on the happy train"]),
    _s("hello-friends", "Hello Hello Friends", "sunrise", 108, 62, [
        ["Hello hello how are you", "I am happy how about you", "Wave your hand and say hello", "Now we are friends and off we go"],
        ["Kiki is a cuddly bear", "Naila has a bunny hop", "Syssi is a little chick", "Together we will never stop"],
        ["Shake a hand and give a smile", "Sit together for a while", "Sing a song and play a game", "Tell me tell me what is your name"],
    ], ["Hello hello friends", "Happy to see you", "Hello hello friends", "Let us sing it through"]),
    _s("kind-and-gentle", "Gentle Hands", "garden", 88, 58, [
        ["Gentle hands to pet the kitty", "Gentle hands to hold a flower", "Gentle hands to help a friend", "Gentle hands have special power"],
        ["Soft voice when the baby sleeps", "Kind words when a friend is sad", "Little things we do with love", "Make the whole world feel glad"],
        ["Kiki gives a gentle pat", "Naila gives a little hug", "Syssi helps a tiny bird", "And a little ladybug"],
    ], ["Be kind be gentle", "In everything you do", "Be kind be gentle", "And kindness comes back to you"]),
    _s("snack-time", "Snack Time", "room", 104, 60, [
        ["My tummy rumbles rumble rumble", "Is it time for something small", "Apple slices crunchy crackers", "Yummy snacks for one and all"],
        ["Wash our hands and sit together", "Pass the plate and take a few", "Cheese and grapes and little berries", "Some for me and some for you"],
        ["Kiki munches on a banana", "Naila nibbles carrot sticks", "Syssi pecks a tiny cracker", "Snack time is the best of picks"],
    ], ["Snack time snack time", "Munch munch munch", "Snack time snack time", "A happy little lunch"]),
    _s("opposites", "Opposites Song", "rainbow", 104, 62, [
        ["Up is high and down is low", "Fast is quick and slow is slow", "Big is large and small is tiny", "Dull is flat and new is shiny"],
        ["Hot is warm like summer sun", "Cold is ice that is so much fun", "Loud is noisy like a drum", "Quiet is a whisper hum"],
        ["Kiki stands up very tall", "Syssi curls up very small", "Naila jumps in and jumps out", "Opposites are fun to shout"],
    ], ["Opposites opposites", "Let us learn them all", "Up and down and in and out", "Big and very small"]),
    _s("the-moon-and-me", "The Moon and Me", "night", 84, 57, [
        ["The moon is floating like a boat", "Across the dark and starry sea", "It shines a silver light so soft", "It watches over you and me"],
        ["The owl is hooting in the tree", "The crickets chirp a gentle tune", "The world is quiet calm and still", "Beneath the friendly glowing moon"],
        ["Kiki waves up to the moon", "Naila blows the stars a kiss", "Syssi whispers sweet good night", "Nothing is as calm as this"],
    ], ["Moon moon shining bright", "Keep us safe all through the night", "Moon moon up so high", "Sing a gentle lullaby"]),
    _s("playground", "Playground Fun", "rainbow", 112, 60, [
        ["Climb the ladder to the top", "Down the slide we go whee", "Swing up high into the sky", "Playground fun for you and me"],
        ["Spin around on the merry go round", "Bounce up and down on the seesaw", "Dig in the sandbox build a hill", "Everybody shouts hurrah"],
        ["Kiki takes his turn to slide", "Naila waits and counts to three", "Syssi swings and sings a song", "Taking turns is fun you see"],
    ], ["Playground playground", "Run and jump and play", "Playground playground", "Having fun all day"]),
    _s("helping-hands", "Helping Hands", "city", 100, 59, [
        ["I can help to set the table", "Forks and spoons and plates and cups", "I can help to feed the puppy", "Fill the bowl and fill it up"],
        ["I can help to water flowers", "I can help to carry bags", "I can help my little brother", "Find his blocks and find his tags"],
        ["Kiki helps his grandma cook", "Naila helps her dad to clean", "Syssi helps her mom with laundry", "Best helpers you have seen"],
    ], ["Helping hands helping hands", "Everybody lend a hand", "Helping hands helping hands", "Working together is so grand"]),
    _s("seasons", "Four Seasons", "garden", 96, 60, [
        ["In spring the flowers start to bloom", "The baby birds begin to sing", "The grass is green the sky is blue", "It is a happy time in spring"],
        ["In summer days are long and hot", "We swim and splash and play outside", "In autumn leaves turn red and brown", "And down the windy hill we slide"],
        ["In winter snowflakes drift and fall", "We build a snowman white and round", "Then spring comes back to start again", "The seasons turn around and round"],
    ], ["Spring and summer autumn winter", "Four seasons in a year", "Spring and summer autumn winter", "Every season brings us cheer"]),
    _s("bubbles-up", "Bubbles Up High", "bubbles", 108, 62, [
        ["Dip the wand and blow so soft", "A bubble floats up in the air", "Round and shiny like a ball", "Bubbles drifting everywhere"],
        ["Big ones small ones float and dance", "Rainbow colors swirl inside", "Catch one on your fingertip", "Watch it wobble watch it slide"],
        ["Kiki blows a giant one", "Naila chases them around", "Syssi pops them with her beak", "Pop pop pop is the sound"],
    ], ["Bubbles bubbles up so high", "Floating floating in the sky", "Bubbles bubbles pop pop pop", "Blow some more and never stop"]),
    _s("puppy-love", "My Little Puppy", "meadow", 104, 60, [
        ["I have a puppy soft and brown", "He wags his tail when I come home", "He licks my face and jumps around", "He chases after every bone"],
        ["We go for walks along the park", "He sniffs the flowers and the trees", "He barks hello to every bird", "And rolls around upon his knees"],
        ["Kiki throws a little ball", "Naila gives a gentle pat", "Syssi laughs and runs along", "Puppy chases after that"],
    ], ["Woof woof little puppy", "You are my best friend", "Woof woof little puppy", "Our fun will never end"]),
    _s("music-band", "Our Music Band", "party", 116, 62, [
        ["Kiki plays the big bass drum", "Boom boom boom it goes", "Naila plays the tiny flute", "Sweet and soft it flows"],
        ["Syssi shakes the shaker loud", "Shake shake shake it high", "Strum the little ukulele", "Music fills the sky"],
        ["Tap the sticks and ring the bell", "Clap your hands with all your might", "Everybody join the band", "Music makes the world so bright"],
    ], ["We are the music band", "Playing all across the land", "Bang the drum and shake and strum", "Come and join our band"]),
    _s("growing-up", "When I Grow Up", "sunrise", 100, 60, [
        ["When I grow up I want to be", "A doctor helping people feel fine", "Or maybe I will drive a train", "Along a long and winding line"],
        ["When I grow up I want to be", "A painter painting skies of blue", "Or maybe I will build a house", "With windows and a garden too"],
        ["Kiki wants to be a chef", "Naila wants to teach and read", "Syssi wants to fly a plane", "We can be whatever we need"],
    ], ["When I grow up grow up", "I can be anything", "When I grow up grow up", "Dream and learn and sing"]),
    _s("thank-you-day", "Thank You for Today", "night", 88, 58, [
        ["Thank you for the morning sun", "Thank you for the games and fun", "Thank you for the food I ate", "Thank you for my friends so great"],
        ["Thank you for the rain that falls", "Thank you for the birds that call", "Thank you for my cozy bed", "Thank you for the books I read"],
        ["Kiki Naila Syssi too", "Say thank you for all we do", "Every day is a gift so sweet", "Thank you for the friends we meet"],
    ], ["Thank you thank you for today", "For the friends and for the play", "Thank you thank you we all say", "Thank you for this happy day"]),
    _s("little-boat", "Paddle Little Boat", "sea", 96, 59, [
        ["Our little boat is painted blue", "It rocks upon the gentle sea", "We pull the oars and off we float", "Kiki Naila Syssi and me"],
        ["The seagulls fly above our heads", "The dolphins jump and splash and play", "We wave hello to every wave", "And sail along the sunny bay"],
        ["The wind is blowing soft and warm", "The sun is sinking orange and red", "We row back home across the sea", "And then it is time for bed"],
    ], ["Paddle paddle little boat", "On the water we will float", "Paddle paddle side by side", "On a happy ocean ride"]),
]
