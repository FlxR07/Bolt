require("dotenv").config();

const fs = require("fs");

const {
    Client,
    GatewayIntentBits,
    ActivityType
} = require("discord.js");

const {
    Manager
} = require("erela.js");

// ===============================
// التوكن
// ===============================
let TOKEN = null;

if (fs.existsSync("token.txt")) {

    TOKEN = fs.readFileSync("token.txt", "utf8").trim();

} else if (process.env.TOKEN) {

    TOKEN = process.env.TOKEN;

} else {

    console.log("❌ ضع التوكن في token.txt أو .env");
    process.exit(1);
}

// ===============================
// البوت
// ===============================
const client = new Client({
    intents: [
        GatewayIntentBits.Guilds,
        GatewayIntentBits.GuildMessages,
        GatewayIntentBits.MessageContent,
        GatewayIntentBits.GuildVoiceStates
    ]
});

// ===============================
// Lavalink
// ===============================
client.manager = new Manager({

    nodes: [
        {
            identifier: "main",

            host: process.env.LAVALINK_HOST || "localhost",

            port: Number(process.env.LAVALINK_PORT) || 2333,

            password: process.env.LAVALINK_PASS || "youshallnotpass",

            secure: false,

            retryAmount: 999999,
            retryDelay: 5000
        }
    ],

    send(id, payload) {

        const guild = client.guilds.cache.get(id);

        if (guild) {
            guild.shard.send(payload);
        }
    }
});

// ===============================
// Lavalink Events
// ===============================
client.manager
    .on("nodeConnect", (node) => {

        console.log(`✅ Lavalink node "${node.options.identifier}" connected`);

    })

    .on("nodeError", (node, error) => {

        console.log(`❌ Lavalink Error: ${error.message}`);

    })

    .on("nodeDisconnect", () => {

        console.log(`❌ Lavalink disconnected`);

    });

// ===============================
// Ready
// ===============================
client.once("ready", async () => {

    console.log(`✅ ${client.user.tag} شغال`);

    client.user.setActivity("🎵 ش <أغنية>", {
        type: ActivityType.Listening
    });

    client.manager.init(client.user.id);

    console.log("🎵 البوت جاهز");
});

// ===============================
// Voice Update
// ===============================
client.on("raw", (packet) => {
    client.manager.updateVoiceState(packet);
});

// ===============================
// أوامر
// ===============================
client.on("messageCreate", async (message) => {

    if (message.author.bot || !message.guild) return;

    const args = message.content.trim().split(/ +/);

    const command = args.shift().toLowerCase();

    // ===========================
    // تشغيل
    // ===========================
    if (command === "ش") {

        const query = args.join(" ");

        if (!query) {
            return message.channel.send("📝 استخدم: ش <اسم الأغنية>");
        }

        const voiceChannel = message.member.voice.channel;

        if (!voiceChannel) {
            return message.channel.send("🎧 ادخل روم صوتي");
        }

        let player = client.manager.players.get(message.guild.id);

        if (!player) {

            player = client.manager.create({
                guild: message.guild.id,
                voiceChannel: voiceChannel.id,
                textChannel: message.channel.id,
                volume: 100,
                selfDeafen: true
            });

            player.connect();
        }

        let res;

        try {

            res = await client.manager.search(query, message.author);

            if (
                !res ||
                !res.tracks ||
                res.tracks.length === 0
            ) {
                return message.channel.send("❌ مش لاقي الأغنية");
            }

        } catch (err) {

            console.log(err);

            return message.channel.send("❌ حصل خطأ أثناء البحث");
        }

        const track = res.tracks[0];

        player.queue.add(track);

        await message.channel.send(
            `🎵 أضفت: **${track.title}**`
        );

        if (
            !player.playing &&
            !player.paused
        ) {

            player.play();
        }
    }

    // ===========================
    // تخطي
    // ===========================
    else if (command === "س") {

        const player = client.manager.players.get(message.guild.id);

        if (!player) {
            return message.channel.send("❌ مفيش تشغيل");
        }

        player.stop();

        message.channel.send("⏭️ تخطيت");
    }

    // ===========================
    // وقف
    // ===========================
    else if (command === "اسكت") {

        const player = client.manager.players.get(message.guild.id);

        if (!player) {
            return message.channel.send("❌ مفيش تشغيل");
        }

        player.destroy();

        message.channel.send("🛑 وقفت التشغيل");
    }

    // ===========================
    // الصوت
    // ===========================
    else if (command === "v") {

        const player = client.manager.players.get(message.guild.id);

        if (!player) {
            return message.channel.send("❌ مفيش تشغيل");
        }

        const volume = Number(args[0]);

        if (isNaN(volume) || volume < 1 || volume > 200) {
            return message.channel.send("🔊 من 1 لـ 200");
        }

        player.setVolume(volume);

        message.channel.send(`🔊 الصوت: ${volume}%`);
    }

    // ===========================
    // باس بوست
    // ===========================
    else if (command === "b") {

        const player = client.manager.players.get(message.guild.id);

        if (!player) {
            return message.channel.send("❌ مفيش تشغيل");
        }

        const bass = Number(args[0]);

        if (isNaN(bass) || bass < 0 || bass > 10) {
            return message.channel.send("🎵 من 0 لـ 10");
        }

        player.setEQ([
            {
                band: 0,
                gain: bass * 0.25
            },
            {
                band: 1,
                gain: bass * 0.25
            },
            {
                band: 2,
                gain: bass * 0.25
            }
        ]);

        message.channel.send(`🎵 الباس: ${bass}`);
    }

    // ===========================
    // لوب
    // ===========================
    else if (command === "لوب") {

        const player = client.manager.players.get(message.guild.id);

        if (!player) {
            return message.channel.send("❌ مفيش تشغيل");
        }

        player.setTrackRepeat(!player.trackRepeat);

        message.channel.send(
            player.trackRepeat
                ? "🔁 فعلت اللوب"
                : "❌ قفلت اللوب"
        );
    }

    // ===========================
    // القائمة
    // ===========================
    else if (command === "قائمة") {

        const player = client.manager.players.get(message.guild.id);

        if (!player || !player.queue.current) {
            return message.channel.send("📭 القائمة فاضية");
        }

        let text = `🎶 الحالية:\n${player.queue.current.title}\n\n`;

        if (player.queue.length > 0) {

            text += "📋 القادمة:\n";

            player.queue.slice(0, 10).forEach((track, i) => {

                text += `${i + 1}. ${track.title}\n`;

            });
        }

        message.channel.send(text);
    }

    // ===========================
    // خروج
    // ===========================
    else if (command === "اطلع") {

        const player = client.manager.players.get(message.guild.id);

        if (!player) {
            return message.channel.send("❌ مش داخل");
        }

        player.destroy();

        message.channel.send("👋 طلعت");
    }
});

// ===============================
// Events
// ===============================
client.manager.on("trackStart", (player, track) => {

    const channel = client.channels.cache.get(player.textChannel);

    if (channel) {

        channel.send(
            `🎶 الآن يشغل:\n**${track.title}**`
        );
    }
});

client.manager.on("queueEnd", (player) => {

    const channel = client.channels.cache.get(player.textChannel);

    if (channel) {

        channel.send("📭 خلصت القائمة");
    }

    player.destroy();
});

// ===============================
// Errors
// ===============================
process.on("unhandledRejection", (err) => {

    console.error("Unhandled Rejection:", err);

});

process.on("uncaughtException", (err) => {

    console.error("Uncaught Exception:", err);

});

// ===============================
// Login
// ===============================
client.login(TOKEN)
    .then(() => {

        console.log("🎵 البوت شغال");

    })
    .catch((err) => {

        console.error("❌ Login Error:", err);

    });