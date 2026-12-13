This is a pretty useful tool to update Odoo installations after tax
reforms on the official charts of accounts, or to apply fixes performed
on the chart template.

The wizard:

- Allows the user to compare a chart and a template showing differences
  on accounts, taxes, tax codes and fiscal positions.
- It may create the new account, taxes, tax codes and fiscal positions
  detected on the template.
- It can also update (overwrite) the accounts, taxes, tax codes and
  fiscal positions that got modified on the template.

Note (Odoo 20 port): the ``account.group`` model no longer exists in Odoo 20
(account hierarchy is now derived from the account codes), so the "account
groups" comparison/update feature of previous versions has been removed.
