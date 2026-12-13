# Ethics and safety

* **No real users, no real data.** Honeypot instances run nothing but the honeypots, the capture and
  the disclosure modules. Cowrie emulates a shell; it never executes attacker commands on the host.
* **IPv4 closed.** Only the management allow-list reaches port 2222 over IPv4. The config loader
  rejects allow-lists broader than /24.
* **Bounded outbound traffic.** Disclosure modules send a few thousand ordinary requests per run
  (HTTP GETs, DNS AAAA queries) — comparable to a single user browsing — twice a day.
* **Do not attract legitimate users.** Do not list honeypots in public resolver/NTP pools or
  anywhere real clients would use them.
* **Publishing data.** Cloud addresses are reassigned to other tenants after you release them.
  Before publishing logs, lists or configs, replace your instances' addresses (e.g., with
  `2001:db8::/32`) so you do not expose hosts that now belong to someone else. Scanner addresses
  belong to their operators; anonymize them unless they are acknowledged scanners.
* **Contacting scanner operators** is legitimate and often the only way to explain an observation.
* Check your institution's review requirements and your cloud provider's acceptable-use policy.
