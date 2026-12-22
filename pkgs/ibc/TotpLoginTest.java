// SPDX-License-Identifier: GPL-3.0-or-later
package ibcalpha.ibc;

final class TotpLoginTest {
    public static void main(String[] args) throws Exception {
        // RFC 6238 SHA-1 public test vector, reduced to six digits.
        String uri = "otpauth://totp/RFC6238?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ";
        if (!TotpLogin.code(uri, 59).equals("287082")) throw new AssertionError("SHA-1 vector");
        if (!TotpLogin.code(uri, 1111111109L).equals("081804")) throw new AssertionError("Leading zero vector");
        try {
            TotpLogin.code(uri + "&digits=8", 59);
            throw new AssertionError("Unsupported parameters accepted");
        } catch (IllegalArgumentException expected) {
            // Expected.
        }
    }
}
