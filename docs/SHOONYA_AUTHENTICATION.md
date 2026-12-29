# Shoonya authentication

The current Shoonya API documentation describes OAuth auth-code exchange. The integration uses the documented checksum SHA256(client_id + secret_code + auth_code) and the SDK `gen_access_token(uid, code, appkey)` method.

The API access token is a secret and is treated as valid for 24 hours. There is no assumption of a refresh-token endpoint. The application must request a new OAuth login after expiry.

Before connecting, confirm API access is enabled for the account, required exchange segments are enabled, the system clock is NTP-synchronized, and credentials are provisioned server-side. Do not place credentials in frontend settings or logs.

References:
- https://www.shoonya.com/api-documentation/auth-overview
- https://www.shoonya.com/api-documentation/quick-start
- https://www.shoonya.com/api-documentation/prerequisites

This implementation currently provides the checksum and SDK adapter contract only. It does not claim a completed end-to-end broker login until tested with approved credentials and the official SDK version.
