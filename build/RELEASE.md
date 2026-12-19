# Build and release

## Build a package

Every push and pull request runs the Windows CI job. The runner downloads the pinned build references in `build/dependencies.json`, compiles the original projects, checks the runtime dependencies, runs the test suites, and uploads a ZIP, SHA-256 checksum and signed build record as CI artifacts. CI never installs the game or includes the TaleWorlds DLLs.

Use the Actions page to download a package for testing on a real game installation. The local build and CI use the same CMD packaging steps.

## Change the version

`VERSION` is the release version, with three numeric parts. The game metadata, assembly versions, download name and version labels are synced from it.

Run this from the repository root to update all version fields:

```powershell
.\build\Sync-Version.ps1 -Version 1.2.0
.\build\Sync-Version.ps1 -Check
```

You can also edit VERSION, then run the sync script without arguments. Commit the changes together. The check fails if any version field is out of sync.

The Bannerlord reference version, System.Management, Harmony, SharpCompress and OptiScaler version are separate from the mod version. Update them only when needed. Review dependency hashes and test the new package in the game. NuGet restore is locked by `src/BannerlordFG.Setup/packages.lock.json`, including transitive versions and package hashes. When intentionally updating a PackageReference, regenerate the lock using MSBuild from the Visual Studio Developer Command Prompt:

```cmd
msbuild src\BannerlordFG.Setup\BannerlordFG.Setup.csproj /t:Restore /p:RestoreLockedMode=false /p:RestoreForceEvaluate=true
```

Review and commit the updated lock with the dependency change. Normal builds fail rather than silently changing the restored packages.

### Updating OptiScaler

The mod ships one patched file, `OptiScalerLive/OptiScaler.dll`, built from the same commit as the official nightly it downloads. To move to a new nightly, change all of these together:

1. `Tag`, `AssetName` and `PinnedSha256` in `src/BannerlordFG.Setup/OptiInstaller.cs`. Keep the old pair as a historical tag so older installs still uninstall and recover.
2. `PatchedOptiScalerCommit` there, and `optiscalerLive.nightly` and `optiscalerLive.commit` in `build/dependencies.json`, to the nightly's upstream commit.
3. Run `build\Build-OptiScaler.ps1 -Force`. If `git apply --check` fails, rebase `patches/optiscaler/*.patch` on the new commit (the files stay LF).
4. Test in the game: change the multiplier and the sharpening with XeFG running, and look for `Live control:` lines in `OptiScaler.log`.

MFG Unlocker is pinned by URL and two SHA-256 values in the same file. A new release needs all three updated, then the same in-game test.

## Publish a release

### Option 1: Create the release on GitHub

1. Merge the changes into main and wait for CI to pass.
2. Download the CI artifact and test it in Bannerlord.
3. Go to Releases, select Draft a new release, and create a tag matching VERSION (for example, v1.2.0). Select main or the tested commit on main as the target.
4. Write your release notes and publish the release. GitHub Actions will build, test, attest and attach only the ZIP to your release. Do not upload a separate ZIP with the same name.
5. Wait for the Actions run to pass, then download and test the actual release ZIP. Use that same ZIP for Nexus Mods.

The release is public before the assets are ready. Saving a draft without publishing does not trigger the release event. This option requires release assets to remain editable (GitHub immutable releases cannot accept new assets after publishing).

### Option 2: Create a tag first

1. Merge the changes into main and wait for CI to pass.
2. Create and push a tag matching VERSION, such as:

   ```sh
   git tag -a v1.2.0 -m "BannerlordFG v1.2.0"
   git push origin v1.2.0
   ```

3. The tag build validates the version, checks that the commit is on main, tests the package, creates an attestation, and creates a **draft** release if no release exists.
4. Download the ZIP from the draft and test it in Bannerlord. Use this same ZIP for Nexus Mods and GitHub Releases. Publish the draft only after the in-game tests pass.

A tag that does not match VERSION or is not on main fails. Existing release notes and assets are never overwritten. If a tag push and a published release both trigger the workflow, a complete package with valid provenance for that tag and commit is kept. If an incomplete set contains files that do not match the new build, the workflow stops for manual review. Untagged builds only produce CI artifacts.

## Verify a CI release

The release contains only the mod ZIP. The checksum and signed build-info.json are in the Actions artifact for 30 days. Use the tag and commit you trust. In Bash, replace the example values with the release you want to check.

```bash
repo=luizbizzio/bannerlordfg
tag=v1.2.0
commit=$(gh api "repos/$repo/commits/refs/tags/$tag" --jq .sha)
gh attestation verify "BannerlordFG-$tag.zip" --repo "$repo" --source-ref "refs/tags/$tag" --source-digest "$commit" --signer-workflow "$repo/.github/workflows/build.yml"
```

CI normalizes ZIP paths, order, dates and permissions after the Windows build. The local CMD still creates a regular archive. Compare extracted files when checking a local build against CI. A new compiler or compression library can still change output.

If an upload fails, rerun the failed job first. It uses the original artifact while it is available. If the ZIP is already present, the workflow verifies its attestation for the exact tag and commit and skips the upload. Review unsigned or incomplete assets manually. Old release assets are left unchanged. To audit the build record, download the matching Actions artifact and verify its checksum and build-info.json attestation.

To retry a release build from a tag, choose the tag in the Actions workflow dispatch form and enable the release_tag option. The version and main branch checks still apply.
