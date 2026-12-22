// SPDX-License-Identifier: GPL-3.0-or-later
package ibcalpha.ibc;

import java.awt.Window;
import java.net.URI;
import java.net.URLDecoder;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.time.Instant;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import javax.swing.JButton;
import javax.swing.JTextField;
import javax.swing.Timer;

final class TotpLogin {
    private static final String ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
    private static boolean scheduled;

    private TotpLogin() {}

    static void handle(Window window) {
        String path = System.getenv("IB_GATEWAY_TOTP_FILE");
        if (path == null || scheduled || !isPrompt(window)) return;

        JTextField field = SwingUtils.findTextField(window, 0);
        JButton submit = SwingUtils.findButton(window, "OK");
        if (field == null || SwingUtils.findTextField(window, 1) != null || submit == null
                || !field.isShowing() || !field.isEditable() || !field.getText().isEmpty()
                || !submit.isShowing()) return;

        scheduled = true;
        long remaining = 30 - Math.floorMod(Instant.now().getEpochSecond(), 30);
        int delay = remaining <= 5 ? (int) (remaining * 1000 + 300) : 0;
        Timer timer = new Timer(delay, event -> {
            if (!window.isShowing() || !field.isShowing() || !field.getText().isEmpty()) return;
            try {
                String entry = Files.readString(Paths.get(path)).trim();
                field.setText(code(entry, Instant.now().getEpochSecond()));
                if (!submit.isEnabled()) {
                    field.setText("");
                    return;
                }
                submit.doClick();
                Utils.logToConsole("Mobile Authenticator code submitted");
            } catch (Exception error) {
                field.setText("");
                Utils.logError("Mobile Authenticator submission failed; use manual login");
            }
        });
        timer.setRepeats(false);
        timer.start();
    }

    private static boolean isPrompt(Window window) {
        for (String label : new String[]{"Enter Mobile Authenticator", "Mobile Authenticator App Code",
                "Authenticator app code"}) {
            if (SwingUtils.findLabel(window, label) != null || SwingUtils.findTextArea(window, label) != null) {
                return true;
            }
        }
        return false;
    }

    static String code(String entry, long seconds) throws Exception {
        URI uri = URI.create(entry);
        if (!"otpauth".equals(uri.getScheme()) || !"totp".equals(uri.getHost()) || uri.getRawQuery() == null) {
            throw new IllegalArgumentException("Expected a TOTP URI");
        }
        Map<String, String> params = new HashMap<>();
        for (String pair : uri.getRawQuery().split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length != 2 || params.putIfAbsent(parts[0], URLDecoder.decode(parts[1], "UTF-8")) != null) {
                throw new IllegalArgumentException("Invalid TOTP parameters");
            }
        }
        if (!"SHA1".equalsIgnoreCase(params.getOrDefault("algorithm", "SHA1"))
                || !"6".equals(params.getOrDefault("digits", "6"))
                || !"30".equals(params.getOrDefault("period", "30"))) {
            throw new IllegalArgumentException("Unsupported TOTP parameters");
        }
        byte[] key = decodeBase32(params.getOrDefault("secret", ""));
        try {
            Mac mac = Mac.getInstance("HmacSHA1");
            mac.init(new SecretKeySpec(key, "HmacSHA1"));
            byte[] digest = mac.doFinal(ByteBuffer.allocate(8).putLong(Math.floorDiv(seconds, 30)).array());
            int offset = digest[digest.length - 1] & 15;
            int value = ByteBuffer.wrap(digest, offset, 4).getInt() & Integer.MAX_VALUE;
            return String.format(Locale.ROOT, "%06d", value % 1_000_000);
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }

    private static byte[] decodeBase32(String value) {
        String source = value.toUpperCase(Locale.ROOT).replaceFirst("=+$", "");
        if (!source.matches("[A-Z2-7]{16,128}")) throw new IllegalArgumentException("Invalid TOTP key");
        byte[] bytes = new byte[source.length() * 5 / 8];
        int bits = 0, acc = 0, index = 0;
        for (char symbol : source.toCharArray()) {
            acc = (acc << 5) | ALPHABET.indexOf(symbol);
            bits += 5;
            if (bits >= 8) {
                bits -= 8;
                bytes[index++] = (byte) (acc >> bits);
            }
        }
        return bytes;
    }
}
