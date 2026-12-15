<!-- last_verified: 2026-12-15 -->
# Set up Backblaze B2

Run `pnpm run setup` from the repository root to create `.env` before adding
credentials. If you need an account, follow the [quick start](../README.md#quick-start).

## Bucket and credentials

<!-- gen:begin b2-credentials -->
Open the [Backblaze B2 console](https://secure.backblaze.com/b2_buckets.htm?utm_source=github&utm_medium=referral&utm_campaign=ai_artifacts&utm_content=b2ai-cosmos-synthetic-data-releases) and create a private bucket.
Create a `Read and Write` application key restricted to that bucket.
Copy the key when it is created. B2 displays the application key only once.

Open the repository's `.env` file and fill in these required values:

- `B2_APPLICATION_KEY_ID`: B2 application key ID (**keyID** in the B2 console); use a key scoped to the test bucket
- `B2_APPLICATION_KEY`: B2 application key (**applicationKey**), shown once at creation
- `B2_BUCKET_NAME`: bucket unique name (**Bucket Unique Name** in the B2 console)
- `B2_REGION`: the region inside the bucket's **Endpoint** (`s3.<region>.backblazeb2.com`); the S3 endpoint is derived from it
<!-- gen:end b2-credentials -->

See the Backblaze guides for [creating a bucket](https://www.backblaze.com/docs/cloud-storage-create-and-manage-buckets)
and [creating application keys](https://www.backblaze.com/docs/cloud-storage-create-and-manage-app-keys).
The repository's [.env.example](../.env.example) documents optional settings.

## Scope the key

Use a dedicated test bucket and one application key restricted to it:

| Setting | Value | Why |
|---|---|---|
| Bucket | private, a test bucket used only by this sample | playback uses presigned URLs, so nothing needs to be public |
| Allow access to | that one bucket | the key cannot read or delete anything else |
| Type of access | Read and Write | the app reads captures, writes runs and releases, copies objects into releases, and deletes unpublished runs |
| File name prefix | leave empty | the bucket explorer lists the whole bucket; the pipeline itself writes only under `DATA_PREFIX` (default `robot-data/`) |

If the bucket must also hold other data, set `DATA_PREFIX` to a prefix of its
own and `ALLOWED_KEY_PREFIX` to the same value to confine the explorer's
key-addressed reads and deletes.

No bucket CORS rule is needed: the browser never writes to B2, and `<video>`
playback of a presigned GET is not a cross-origin fetch.

## Clean up a test bucket

Deleting an unpublished run from its page removes its `synthetic/<run>/`
objects. Releases are immutable in the app; to remove everything the sample wrote,
delete only its prefix (never the whole bucket): review with
`b2 ls --recursive b2://<bucket>/robot-data/`, then run
`b2 rm --recursive --versions b2://<bucket>/robot-data/`, or delete the
`robot-data/` folder under **Buckets > Browse Files** in the B2 web console. Check the console for
retained file versions, delete the bucket if it was created only for testing,
and revoke its application key when you are finished.
