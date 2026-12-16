// Ensure Metro recognizes video / audio assets
const { getDefaultConfig } = require('expo/metro-config');
const config = getDefaultConfig(__dirname);

// Guarantee common video & audio formats are treated as assets
const extra = ['mp4', 'mov', 'm4v', 'm4a', 'mp3', 'wav'];
config.resolver.assetExts = Array.from(new Set([...config.resolver.assetExts, ...extra]));

module.exports = config;
