# Revenue switches

Everything here ships **off**. Each item turns on by editing one value in `site/support.json`
(on github.com: open the file, click the pencil, edit, commit to `main`). The site redeploys by itself.

| What | Where it shows | Turn it on |
| --- | --- | --- |
| Email list | Footer and About page | Make a free Kit (kit.com) landing page, paste its https link into `newsletter_url` |
| Spreadsheet for sale | Footer and About page | Paste the Etsy listing link into `product_url` |
| Tip link | Footer and About page | Make a Ko-fi page (free mode: 0% on one-off tips), paste its link into `tips_url` |
| Moving quote (U-Pack) | Bottom of each city's sheet | After FlexOffers approves you, paste your tracking link into the `moving-container` entry's `url` and set `enabled` to `true` |
| Job listings (ZipRecruiter) | Bottom of each city's sheet | After approval, paste the search link; `{job}` and `{city}` are filled in for each city |
| Renters insurance (Lemonade) | Bottom of each city's sheet | After approval, paste the link and set `enabled` to `true` |

In a link, `{city}`, `{state}` and `{job}` are replaced with the city (and job) the visitor has open.

## Rules the code enforces

- A paid link appears only when `enabled` is `true` **and** the URL starts with `https://`.
- Paid links always show the `disclosure` line under them and carry `rel="sponsored"`, as the FTC and Google expect.
- They are drawn after the numbers, in their own box, and never touch ranking or any figure.
- Clicks are counted in GoatCounter as `partner_click` and `support_click`, so you can see which links people use.

`tests/test_support.py` checks these rules on every pull request.
