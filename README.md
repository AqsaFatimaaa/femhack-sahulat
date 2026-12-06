# femhack-sahulat
A serverless data pipeline for moving booking data from AWS into
Snowflake and making it available for analytics.

> **Project status:** AWS and Snowflake resources have been created, but
> end-to-end loading still needs validation. Confirm the Lambda/SQS
> message format, Snowflake secret, and table-column mappings before
> treating the pipeline as production-ready.

## Architecture

``` text
Booking source
    |
    v
Ingest Lambda
    |
    v
Amazon S3 (booking JSON files)
    |
    v
SQS queue
    |
    v
Loader Lambda
    |
    v
Snowflake: SAHULAT_DB.CORE
    |
    +--> RAW_BOOKING_FILES
    +--> STG_BOOKINGS
    +--> BOOKINGS
    |
    v
Analytics dashboard
```

## Repository structure

``` text
README.md
lambdas/
  ingest/
    lambda_function.py
    build_reference.py
  router/
    router_lambda.py
  loader/
    loader_lambda.py
snowflake/
  snowflake_setup.sql
dashboard/
  app.py
docs/
  architecture.png
  screenshots/
```

## Components

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  Ingest Lambda                       Accepts or prepares incoming
                                      booking data and starts ingestion.

  `build_reference.py`                Helper script used by the ingest
                                      component.

  Router Lambda                       Routes booking-file
                                      notifications/messages to the
                                      processing queue.

  Loader Lambda                       Reads queued work, retrieves the
                                      referenced S3 object, and loads
                                      booking data into Snowflake.

  Snowflake SQL                       Creates or configures database
                                      objects used by the pipeline.

  Dashboard                           Presents booking data for analysis.
  -----------------------------------------------------------------------

## Snowflake objects

The following tables were visible in the Snowflake `SHOW TABLES` result:

-   `SAHULAT_DB.CORE.RAW_BOOKING_FILES`
-   `SAHULAT_DB.CORE.STG_BOOKINGS`
-   `SAHULAT_DB.CORE.BOOKINGS`

Inspect their columns with:

``` sql
DESC TABLE SAHULAT_DB.CORE.RAW_BOOKING_FILES;
DESC TABLE SAHULAT_DB.CORE.STG_BOOKINGS;
DESC TABLE SAHULAT_DB.CORE.BOOKINGS;
```

Check the final table's row count:

``` sql
SELECT COUNT(*) FROM SAHULAT_DB.CORE.BOOKINGS;
```

## AWS configuration checklist

1.  Confirm all Lambda functions are deployed in the intended AWS
    Region.
2.  Confirm the ingest/router workflow writes booking JSON files to the
    expected S3 bucket.
3.  Confirm the SQS message body contains the exact bucket and
    object-key fields expected by the loader.
4.  If queue-triggered processing is intended, confirm the loader has an
    event source mapping for the correct SQS queue.
5.  Confirm the Lambda execution role can read the required S3 objects,
    process/delete queue messages, and retrieve the Snowflake secret.
6.  Include the Snowflake Python connector in the Lambda deployment
    package or an attached Lambda layer.
7.  Confirm environment variables and secret fields match the deployed
    code.

### Snowflake secret

The secret name discussed for this project is:

``` text
sahulat/snowflake
```

Create it in the same AWS Region as the Lambda unless the code
explicitly uses another Region. The JSON keys must match the keys read
by the deployed Lambda code. Never commit credentials, passwords,
private keys, or secret values to this repository.

Example shape only --- replace placeholders inside AWS Secrets Manager,
not in this README:

``` json
{
  "account": "<SNOWFLAKE_ACCOUNT_IDENTIFIER>",
  "user": "<SNOWFLAKE_USERNAME>",
  "password": "<SNOWFLAKE_PASSWORD>",
  "warehouse": "<SNOWFLAKE_WAREHOUSE>",
  "role": "<SNOWFLAKE_ROLE>"
}
```

If key-pair authentication is used, update the secret format and
connector code to match it.

Suggested Lambda environment variable:

  Variable                  Value
  ------------------------- ---------------------
  `SNOWFLAKE_SECRET_NAME`   `sahulat/snowflake`

The Lambda execution role needs `secretsmanager:GetSecretValue`
permission for this secret. Grant only the access required.

## Deployment outline

1.  Review `snowflake/snowflake_setup.sql` and run the required setup
    statements in Snowflake.
2.  Deploy the ingest Lambda from `lambdas/ingest/`.
3.  Deploy the router Lambda from `lambdas/router/`.
4.  Deploy the loader Lambda from `lambdas/loader/`, including its
    Python dependencies.
5.  Configure S3, SQS, Lambda event source mappings, IAM permissions,
    environment variables, and the Secrets Manager secret.
6.  Deploy the dashboard from `dashboard/` with its required
    dependencies and runtime configuration.

Add exact deployment commands and AWS resource names after confirming
them in the account and repository.

## Validation and troubleshooting

### Test the loader

A Lambda console test with an empty event (`{}`) can succeed while
processing no messages. It does **not** prove that a booking was loaded
into Snowflake.

For an SQS-triggered loader, test with a real SQS event or use the
configured SQS event source mapping. The message body must match the
loader's expected schema.

### Check CloudWatch logs

Inspect the latest loader invocation for:

-   SQS records received
-   S3 bucket and object key resolved
-   JSON file successfully read
-   Snowflake connection established
-   Rows inserted or merged
-   Errors and retry behavior

A message such as `queue empty, nothing to load` means the function ran
but received no work to process.

### Check Snowflake

``` sql
SELECT COUNT(*) AS booking_count
FROM SAHULAT_DB.CORE.BOOKINGS;

SELECT *
FROM SAHULAT_DB.CORE.BOOKINGS
LIMIT 20;
```

### Common issues

  -----------------------------------------------------------------------
  Symptom                             What to check
  ----------------------------------- -----------------------------------
  `ResourceNotFoundException` from    Secret name, AWS Region, and
  Secrets Manager                     whether the secret exists.

  `AccessDenied`                      Lambda execution-role permissions
                                      and organization-level explicit
                                      denies.

  `queue empty, nothing to load`      SQS queue, message producer, queue
                                      URL, and event source mapping.

  S3 object not found                 Bucket/key values in the message
                                      and the Lambda role's S3
                                      permissions.

  Snowflake connector import error    Deployment package or Lambda layer.

  Snowflake authentication/connection Secret fields, account identifier,
  error                               authentication method, warehouse,
                                      and network policy.

  SQL column/type error               Compare loader SQL with the actual
                                      `DESC TABLE` output for all three
                                      tables.
  -----------------------------------------------------------------------

## Security

-   Never commit credentials or secret values.
-   Do not paste passwords, private keys, or full secret contents into
    chat or issue trackers.
-   Use least-privilege IAM permissions.
-   Avoid logging booking payloads or customer personal information.
-   Delete SQS messages only after the Snowflake transaction succeeds.
-   Use idempotent inserts or `MERGE` logic so retries do not create
    duplicate bookings.

## Completion checklist

-   [ ] Ingest Lambda writes valid JSON to S3.
-   [ ] Router sends a correctly structured message to SQS.
-   [ ] Loader receives the message and reads the referenced S3 object.
-   [ ] Loader connects to Snowflake using the configured secret.
-   [ ] RAW, STG, and BOOKINGS transformations match the real table
    definitions.
-   [ ] Failed records are handled safely; successful messages are
    acknowledged only after commit.
-   [ ] A Snowflake query confirms the expected booking rows are
    present.
-   [ ] Dashboard displays the loaded data.

