const fs = require('fs');

function fail(message) {
    throw new Error(message);
}

const docs = [
    ['README.md', fs.readFileSync('README.md', 'utf8')],
    ['使用文档.md', fs.readFileSync('使用文档.md', 'utf8')],
];

for (const [name, text] of docs) {
    if (!text.includes('tools\\parse_self_check.py --level lossless --download')) {
        fail(`${name} should document lossless as the default parse/download self-check`);
    }
    if (text.includes('tools\\parse_self_check.py --level standard --download')) {
        fail(`${name} should not document standard as the primary self-check level`);
    }
    if (!text.includes('tools\\parse_self_check.py --qr-login --level lossless --download')) {
        fail(`${name} should document QR login parse/download self-check`);
    }
    if (!text.includes('tools\\v1_20260622_acceptance_check.py --song-id 33894312 --level lossless')) {
        fail(`${name} should document the acceptance check using an existing desktop login cookie`);
    }
    if (!text.includes('summary.complete')) {
        fail(`${name} should explain the final acceptance success marker`);
    }
    if (!text.includes('tools\\quality_audit.py 33894312 --levels lossless,exhigh --download')) {
        fail(`${name} should document high-quality audit levels`);
    }
    if (/"level":\s*"standard"/.test(text)) {
        fail(`${name} should not show member verification examples with standard quality`);
    }
    if (!text.includes('"verify_parse": true')) {
        fail(`${name} should document post-login parse verification for login APIs`);
    }
    if (!text.includes('"fallback_song_ids": "185668,33894312"')) {
        fail(`${name} should document fallback song IDs for post-login verification`);
    }
    if (!text.includes('verification_status') || !text.includes('verification')) {
        fail(`${name} should document post-login verification response fields`);
    }
    if (!text.includes('qr_scan_url') || !text.includes('app_qr_url') || !text.includes('qr_url') || !text.includes('qr_image_url') || !text.includes('deep-link')) {
        fail(`${name} should document QR scan deep-link, image URL, and web fallback fields`);
    }
    if (!text.includes('runtime/config/cookie.txt') || !text.includes('cookie.txt') || !text.includes('MUSIC_U')) {
        fail(`${name} should document active and legacy Cookie file behavior`);
    }
    if (text.includes('不自动读取根目录 `cookie.txt`')) {
        fail(`${name} contradicts the current legacy root cookie fallback behavior`);
    }
    if (!text.includes('tools\\v2_20260622_lossless_candidate_scan.py')) {
        fail(`${name} should document the lossless candidate scan helper`);
    }
    if (!text.includes('无损候选扫描')) {
        fail(`${name} should document the desktop candidate scan entry`);
    }
}

console.log('documentation checks passed');
