# Before / After Examples

Load when you need calibration on how far to cut. Each pair shows the six rules in action.

## PR description sentence

**Before** (16 words):
> Comprehensive error handling has been implemented across all API endpoints to ensure robust and reliable performance.

**After** (8 words):
> We added error handling to every API endpoint.

Cut: `comprehensive`, `robust`, `reliable`, `ensure`. Passive → active. Half the words, same facts.

## Commit subject

**Before:**
> Successfully refactored the user authentication module to leverage a more robust and scalable JWT-based approach

**After:**
> Switch auth to JWT

## README opener

**Before:**
> Welcome to our comprehensive documentation for the FooBar library! FooBar is a cutting-edge, next-generation solution that empowers developers to seamlessly build robust applications at scale.

**After:**
> FooBar is a Rust library for parsing streaming JSON. It handles inputs larger than memory and reports errors with byte offsets.

## Landing hero

**Before:**
> Reimagine how your team unlocks productivity with AI-powered workflows that seamlessly integrate into your existing stack.

**After:**
> Turn Slack threads into Linear tickets. Ships with a Zapier connector.

Note: the "before" could be pasted on any competitor's page unchanged. The "after" can't.

## Session report

**Before:**
> ✅ Successfully implemented the requested changes!
> ✅ All tests are passing
> ✅ Code has been comprehensively reviewed
> 🎉 Ready for merge!

**After:**
> Changed: added `--dry-run` flag to `sync` command, updated help text.
> Failed / open: nothing.
> Next: waiting on you to review.

## Docs sentence

**Before:**
> In order to facilitate the utilization of this feature, it should be noted that users must first ensure that they have obtained the appropriate credentials.

**After:**
> To use this feature, get credentials first.

Cut: `In order to` → `To`, `facilitate the utilization of` → `use`, `it should be noted that` → cut, `ensure that they have obtained` → `get`. 27 words → 7.

## Rule 6 in action

**Strict rewrite** (sounds weird):
> The mutex holds the lock until the goroutine gives back.

**Barbarous test fails — revert to natural:**
> The mutex holds the lock until the goroutine releases it.

`Releases` is technically longer than `gives back`, but it's the right word here. Rule 6 keeps it.

## When jargon stays

**Do not swap:**
> The service is idempotent — retries are safe.

`Idempotent` is precise. Replacing it with "you can call it many times with the same result" loses the term of art the reader knows.
