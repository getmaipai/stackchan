# Security notes

## No unsigned store call (patch SF273)

The asset store keeps installed things such as languages, fonts and face kits, and every one of them is checked against the release key (or the developer key on a developer build). Until SF273 one call inside the unit skipped that check so a fresh robot could install the base face kit built into its app image. The unit no longer carries a face kit, so the call (`maipai_assets_put_image`), its compiled-in hash and its rule are gone. Every kit now comes from the host, signed. The boot purge only erases; it never installs anything.
