# Publishing ReproPrep to the Microsoft Store

## Steps that only you can do
1. **Create a developer account** at https://storedeveloper.microsoft.com (free for individuals; identity check with ID + selfie).
2. In Partner Center: **Apps and games → New product → MSIX or PWA app → reserve the name "ReproPrep".**
3. Open the app → **Product management → Product identity** and copy these three values:
   - `Package/Identity/Name`
   - `Package/Identity/Publisher` (starts with `CN=`)
   - `Package/Properties/PublisherDisplayName`

## Build the upload package
In PowerShell, in this `store` folder:

```powershell
.\build_msix.ps1 -IdentityName "<Name>" -Publisher "<CN=...>" -PublisherDisplayName "<Display name>"
```

This makes `..\dist\ReproPrep.msix`. Upload it under **Packages** in your submission. Microsoft signs it, so no certificate is needed.
Raise `-Version` (e.g. `2.1.1.0`, last number must stay 0) for every new upload.

## Fill in the submission
- **Pricing and availability:** free or paid, markets (all, or pick Gulf / Arab countries).
- **Properties:** category *Developer tools*. Under *Product declarations* nothing special is needed.
- **Age ratings:** answer the questionnaire (no violent content, no user-to-user interaction, no data sharing).
- **Store listings:** copy text from `STORE-LISTING.md`; screenshots from `Screenshots\`.
- **Restricted capability `runFullTrust`:** in the submission's *Submission options*, explain:
  *"ReproPrep is a desktop (Win32) app packaged as MSIX. It needs full trust to run FFmpeg for video conversion, watch user-chosen folders, and receive files from the user's phone over the local network."*

## Files here
| File | What it is |
|---|---|
| `AppxManifest.template.xml` | Package description (name, logos, startup task, firewall rule for Phone Upload) |
| `build_msix.ps1` | Builds the app folder and packs `ReproPrep.msix` |
| `make_assets.py` | Makes the logo images in `Assets\` from `..\reproprep.ico` |
| `make_screenshots.py` | Takes the Store screenshots in English and Arabic |
| `STORE-LISTING.md` | Store text in English and Arabic |
| `tools\` | Microsoft's packaging tools (makeappx, makepri, signtool) |
