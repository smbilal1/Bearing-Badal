export interface paths {
    "/api/v1/admin/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_v1_admin_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/auth/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Refresh */
        post: operations["refresh_api_v1_admin_auth_refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_api_v1_admin_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_v1_admin_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Customers
         * @description Newest first. Use status=trial or status=trial_expired to find accounts to approve.
         */
        get: operations["list_customers_api_v1_admin_customers_get"];
        put?: never;
        /**
         * Create Customer
         * @description The customer is approved at once (no trial). Returns a one-time setup code for their
         *     first login (with their email); it is shown only once.
         */
        post: operations["create_customer_api_v1_admin_customers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Customer */
        get: operations["get_customer_api_v1_admin_customers__customer_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Customer */
        patch: operations["update_customer_api_v1_admin_customers__customer_id__patch"];
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Approve Customer
         * @description Gives a signed-up customer permanent access, during or after their trial. Approving
         *     again changes nothing. A deactivated customer stays blocked until activated.
         */
        post: operations["approve_customer_api_v1_admin_customers__customer_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/deactivate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Deactivate Customer
         * @description Blocks app and WhatsApp access from the next request and signs out every device.
         */
        post: operations["deactivate_customer_api_v1_admin_customers__customer_id__deactivate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/activate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Activate Customer */
        post: operations["activate_customer_api_v1_admin_customers__customer_id__activate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/reset-credential": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reset Credential
         * @description Clears the password, signs out every device, and returns a new one-time setup code.
         */
        post: operations["reset_credential_api_v1_admin_customers__customer_id__reset_credential_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/revoke-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Revoke Sessions */
        post: operations["revoke_sessions_api_v1_admin_customers__customer_id__revoke_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/phones": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Phones */
        get: operations["list_phones_api_v1_admin_customers__customer_id__phones_get"];
        put?: never;
        /** Add Phone */
        post: operations["add_phone_api_v1_admin_customers__customer_id__phones_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/customers/{customer_id}/phones/{phone_id}/deactivate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Deactivate Phone */
        post: operations["deactivate_phone_api_v1_admin_customers__customer_id__phones__phone_id__deactivate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/app-config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get App Config */
        get: operations["get_app_config_api_v1_admin_app_config_get"];
        /**
         * Set App Config
         * @description Apps below this version are told to update before they can be used (NFR-10).
         */
        put: operations["set_app_config_api_v1_admin_app_config_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/brands": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Brands */
        get: operations["list_brands_api_v1_admin_brands_get"];
        put?: never;
        /** Create Brand */
        post: operations["create_brand_api_v1_admin_brands_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/brands/{brand_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Brand */
        get: operations["get_brand_api_v1_admin_brands__brand_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Brand */
        patch: operations["update_brand_api_v1_admin_brands__brand_id__patch"];
        trace?: never;
    };
    "/api/v1/admin/bearings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Search Bearings
         * @description Formatting-tolerant: '6205-2RS' and '6205 2rs' find the same bearing (FR-CAT-2).
         */
        get: operations["search_bearings_api_v1_admin_bearings_get"];
        put?: never;
        /** Create Bearing */
        post: operations["create_bearing_api_v1_admin_bearings_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/bearings/{bearing_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Bearing
         * @description The bearing with all its options, active or not, including stock.
         */
        get: operations["get_bearing_api_v1_admin_bearings__bearing_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Bearing */
        patch: operations["update_bearing_api_v1_admin_bearings__bearing_id__patch"];
        trace?: never;
    };
    "/api/v1/admin/options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Options */
        get: operations["list_options_api_v1_admin_options_get"];
        put?: never;
        /** Create Option */
        post: operations["create_option_api_v1_admin_options_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/catalog-entries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Save Catalog Entry
         * @description Data entry form: one stock-list row (bearing number, brand, optional supplier, city,
         *     stock, price). 201 when a new option was created, 200 when an existing one was updated.
         */
        post: operations["save_catalog_entry_api_v1_admin_catalog_entries_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/options/{option_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Option */
        get: operations["get_option_api_v1_admin_options__option_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Option */
        patch: operations["update_option_api_v1_admin_options__option_id__patch"];
        trace?: never;
    };
    "/api/v1/admin/options/{option_id}/stock": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Set Stock
         * @description Stock and price, edited by hand (FR-ADM-1). Only the fields sent are changed.
         */
        patch: operations["set_stock_api_v1_admin_options__option_id__stock_patch"];
        trace?: never;
    };
    "/api/v1/admin/suppliers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Suppliers */
        get: operations["list_suppliers_api_v1_admin_suppliers_get"];
        put?: never;
        /** Create Supplier */
        post: operations["create_supplier_api_v1_admin_suppliers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/suppliers/{supplier_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Supplier */
        get: operations["get_supplier_api_v1_admin_suppliers__supplier_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Supplier
         * @description Set is_active to false to stop using a supplier; suppliers are never deleted.
         */
        patch: operations["update_supplier_api_v1_admin_suppliers__supplier_id__patch"];
        trace?: never;
    };
    "/api/v1/admin/suppliers/{supplier_id}/emails": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Supplier Email */
        post: operations["add_supplier_email_api_v1_admin_suppliers__supplier_id__emails_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/suppliers/{supplier_id}/emails/{email_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Supplier Email */
        patch: operations["update_supplier_email_api_v1_admin_suppliers__supplier_id__emails__email_id__patch"];
        trace?: never;
    };
    "/api/v1/admin/imports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Imports */
        get: operations["list_imports_api_v1_admin_imports_get"];
        put?: never;
        /**
         * Upload Import
         * @description Validates the file and returns a preview: counts of what would change and every row
         *     error. Nothing in the catalog changes until the import is applied.
         */
        post: operations["upload_import_api_v1_admin_imports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/imports/{import_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Import */
        get: operations["get_import_api_v1_admin_imports__import_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/imports/{import_id}/apply": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Apply Import
         * @description Writes the previewed rows in one transaction. If the catalog changed since the preview
         *     so that rows are no longer valid, nothing is written and the status becomes 'failed'.
         */
        post: operations["apply_import_api_v1_admin_imports__import_id__apply_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/imports/{import_id}/revert": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revert Import
         * @description Restores the values the import replaced and deactivates the rows it created. Only the
         *     most recent applied import can be reverted.
         */
        post: operations["revert_import_api_v1_admin_imports__import_id__revert_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/quotes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Quotes
         * @description Newest first.
         */
        get: operations["list_quotes_api_v1_admin_quotes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/quotes/{quote_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Quote
         * @description The quote with its status history and email delivery status.
         */
        get: operations["get_quote_api_v1_admin_quotes__quote_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/quotes/{quote_id}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Change Status
         * @description requested -> quoted -> closed; cancelled from requested or quoted. closed and cancelled
         *     are final. 409 `invalid_status_transition` or `status_unchanged` otherwise.
         */
        post: operations["change_status_api_v1_admin_quotes__quote_id__status_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/quotes/{quote_id}/emails": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Quote Emails
         * @description Delivery status of the quote's emails (FR-ADM-7). Resend comes in B6.
         */
        get: operations["quote_emails_api_v1_admin_quotes__quote_id__emails_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Overview
         * @description Counts for the tiles (each matches the list it links to), the latest quote requests and
         *     the accounts awaiting approval.
         */
        get: operations["get_overview_api_v1_admin_overview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** @enum {string} */
        AccessStatus: "approved" | "trial" | "trial_expired" | "deactivated";
        /** AdminLoginIn */
        AdminLoginIn: {
            /** Email */
            email: string;
            /** Password */
            password: string;
        };
        /** AdminMeOut */
        AdminMeOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /** Full Name */
            full_name: string;
            /** Role */
            role: string;
        };
        /**
         * AppConfigOut
         * @description Read by the mobile app before login. If its version is lower, it must force an update.
         */
        AppConfigOut: {
            /** Min Mobile Version */
            min_mobile_version: string | null;
        };
        /** AvailabilityCustomerOut */
        AvailabilityCustomerOut: {
            /** Available */
            available: boolean;
        };
        /** AvailabilityIn */
        AvailabilityIn: {
            /**
             * Option Id
             * Format: uuid
             */
            option_id: string;
            /** Quantity */
            quantity: number;
        };
        /** BearingAdminOut */
        BearingAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: string;
            /** Number Normalized */
            number_normalized: string;
            /** Description */
            description: string | null;
            /** Is Active */
            is_active: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** BearingCreateIn */
        BearingCreateIn: {
            /**
             * Number
             * @example 6205-2RS
             */
            number: string;
            /** Description */
            description?: string | null;
        };
        /**
         * BearingCustomerOut
         * @description A bearing number with its active options (bearing detail, FR-CAT-3).
         */
        BearingCustomerOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: string;
            /** Description */
            description: string | null;
            /** Options */
            options: components["schemas"]["BearingOptionCustomerOut"][];
        };
        /** BearingDetailAdminOut */
        BearingDetailAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: string;
            /** Number Normalized */
            number_normalized: string;
            /** Description */
            description: string | null;
            /** Is Active */
            is_active: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Options */
            options: components["schemas"]["BearingOptionAdminOut"][];
        };
        /** BearingListOut */
        BearingListOut: {
            /** Items */
            items: components["schemas"]["BearingAdminOut"][];
            /** Total */
            total: number;
        };
        /**
         * BearingListingCustomerOut
         * @description One search result card: one bearing number in one brand. option_id is what the
         *     availability check and the quote request take.
         */
        BearingListingCustomerOut: {
            /**
             * Option Id
             * Format: uuid
             */
            option_id: string;
            /**
             * Bearing Id
             * Format: uuid
             */
            bearing_id: string;
            /** Bearing Number */
            bearing_number: string;
            /** Description */
            description: string | null;
            brand: components["schemas"]["BrandCustomerOut"];
            /** Type */
            type: string | null;
            /** City */
            city: string | null;
        };
        /** BearingOptionAdminOut */
        BearingOptionAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Bearing Id
             * Format: uuid
             */
            bearing_id: string;
            /** Bearing Number */
            bearing_number: string;
            brand: components["schemas"]["NamedOut"];
            supplier: components["schemas"]["NamedOut"] | null;
            /** Type */
            type: string | null;
            /** Supplier Part No */
            supplier_part_no: string | null;
            /** City */
            city: string | null;
            /** Is Active */
            is_active: boolean;
            /** Stock */
            stock: number;
            /** Price */
            price: number | null;
            /** Stock Updated At */
            stock_updated_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** BearingOptionCustomerOut */
        BearingOptionCustomerOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Type */
            type: string | null;
            /** City */
            city: string | null;
            brand: components["schemas"]["BrandCustomerOut"];
        };
        /** BearingSearchCustomerOut */
        BearingSearchCustomerOut: {
            /** Items */
            items: components["schemas"]["BearingListingCustomerOut"][];
            /** Total */
            total: number;
            filters: components["schemas"]["SearchFiltersCustomerOut"];
        };
        /**
         * BearingUpdateIn
         * @description Only the fields sent are changed.
         */
        BearingUpdateIn: {
            /** Number */
            number?: string | null;
            /** Description */
            description?: string | null;
            /** Is Active */
            is_active?: boolean | null;
        };
        /** Body_upload_import_api_v1_admin_imports_post */
        Body_upload_import_api_v1_admin_imports_post: {
            /**
             * File
             * @description A .csv (UTF-8) or .xlsx file
             */
            file: string;
        };
        /** BrandAdminOut */
        BrandAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Is Active */
            is_active: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** BrandCreateIn */
        BrandCreateIn: {
            /**
             * Name
             * @example SKF
             */
            name: string;
        };
        /** BrandCustomerOut */
        BrandCustomerOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
        };
        /** BrandListOut */
        BrandListOut: {
            /** Items */
            items: components["schemas"]["BrandAdminOut"][];
            /** Total */
            total: number;
        };
        /**
         * BrandUpdateIn
         * @description Only the fields sent are changed.
         */
        BrandUpdateIn: {
            /** Name */
            name?: string | null;
            /** Is Active */
            is_active?: boolean | null;
        };
        /**
         * CatalogEntryIn
         * @description One stock-list row typed in by hand, like a row of the Excel import: the bearing and a
         *     new brand are created when needed, and an existing option with the same bearing, brand,
         *     supplier and type is updated instead of duplicated.
         */
        CatalogEntryIn: {
            /**
             * Bearing Number
             * @description '6014-2Z NKE' works too
             * @example 6014-2Z
             */
            bearing_number: string;
            /**
             * Brand
             * @example NKE
             */
            brand: string;
            /** Supplier Id */
            supplier_id?: string | null;
            /** Type */
            type?: string | null;
            /**
             * City
             * @example Lahore
             */
            city?: string | null;
            /** Description */
            description?: string | null;
            /**
             * Stock
             * @example 14
             */
            stock?: number | null;
            /** Price */
            price?: (number | string) | null;
        };
        /** CatalogEntryOut */
        CatalogEntryOut: {
            option: components["schemas"]["BearingOptionAdminOut"];
            /** Created */
            created: boolean;
        };
        /**
         * CatalogImportDetailOut
         * @description `errors` lists up to the first 1000 problems, each with its file line number.
         */
        CatalogImportDetailOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Filename */
            filename: string;
            /** Status */
            status: string;
            /** Rows Total */
            rows_total: number;
            /** Rows Ok */
            rows_ok: number;
            /** Rows Error */
            rows_error: number;
            summary: components["schemas"]["ImportSummaryOut"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Applied At */
            applied_at: string | null;
            /** Reverted At */
            reverted_at: string | null;
            /** Errors */
            errors: components["schemas"]["ImportRowErrorOut"][];
        };
        /** CatalogImportOut */
        CatalogImportOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Filename */
            filename: string;
            /** Status */
            status: string;
            /** Rows Total */
            rows_total: number;
            /** Rows Ok */
            rows_ok: number;
            /** Rows Error */
            rows_error: number;
            summary: components["schemas"]["ImportSummaryOut"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Applied At */
            applied_at: string | null;
            /** Reverted At */
            reverted_at: string | null;
        };
        /** CustomerAdminOut */
        CustomerAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /** Phone */
            phone: string | null;
            /** Company Name */
            company_name: string | null;
            /** Contact Name */
            contact_name: string | null;
            /** Notes */
            notes: string | null;
            access_status: components["schemas"]["AccessStatus"];
            /** Signed Up */
            signed_up: boolean;
            /** Email Verified At */
            email_verified_at: string | null;
            /** Trial Ends At */
            trial_ends_at: string | null;
            /** Approved At */
            approved_at: string | null;
            /** Is Active */
            is_active: boolean;
            /** Has Password */
            has_password: boolean;
            /** Setup Pending */
            setup_pending: boolean;
            /** Deactivated At */
            deactivated_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /**
         * CustomerCreateIn
         * @description The customer logs in with this email after choosing a password with the setup code.
         */
        CustomerCreateIn: {
            /**
             * Email
             * Format: email
             * @example buyer@company.com
             */
            email: string;
            /** Company Name */
            company_name?: string | null;
            /** Contact Name */
            contact_name?: string | null;
            /** Phone */
            phone?: string | null;
            /** Notes */
            notes?: string | null;
        };
        /** CustomerCreatedOut */
        CustomerCreatedOut: {
            customer: components["schemas"]["CustomerAdminOut"];
            setup: components["schemas"]["SetupCodeOut"];
        };
        /** CustomerListOut */
        CustomerListOut: {
            /** Items */
            items: components["schemas"]["CustomerAdminOut"][];
            /** Total */
            total: number;
        };
        /** CustomerLoginIn */
        CustomerLoginIn: {
            /**
             * Email
             * @example buyer@company.com
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * CustomerMeOut
         * @description What a customer sees about themselves. No admin notes, no credential state.
         *
         *     access_status is "trial" until an admin approves the account, then "approved". During the
         *     trial, show the user when it ends (trial_ends_at).
         */
        CustomerMeOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /** Phone */
            phone: string | null;
            /** Company Name */
            company_name: string | null;
            /** Contact Name */
            contact_name: string | null;
            access_status: components["schemas"]["AccessStatus"];
            /** Trial Ends At */
            trial_ends_at: string | null;
        };
        /**
         * CustomerUpdateIn
         * @description Only the fields sent are changed. Changing the email changes the customer's login.
         */
        CustomerUpdateIn: {
            /** Email */
            email?: string | null;
            /** Phone */
            phone?: string | null;
            /** Company Name */
            company_name?: string | null;
            /** Contact Name */
            contact_name?: string | null;
            /** Notes */
            notes?: string | null;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** ImportListOut */
        ImportListOut: {
            /** Items */
            items: components["schemas"]["CatalogImportOut"][];
            /** Total */
            total: number;
        };
        /** ImportRowErrorOut */
        ImportRowErrorOut: {
            /** Line */
            line: number;
            /** Column */
            column: string | null;
            /** Message */
            message: string;
        };
        /** ImportSummaryOut */
        ImportSummaryOut: {
            /**
             * Brands Created
             * @default 0
             */
            brands_created: number;
            /**
             * Bearings Created
             * @default 0
             */
            bearings_created: number;
            /**
             * Bearings Updated
             * @default 0
             */
            bearings_updated: number;
            /**
             * Options Created
             * @default 0
             */
            options_created: number;
            /**
             * Options Updated
             * @default 0
             */
            options_updated: number;
            /**
             * Stock Updated
             * @default 0
             */
            stock_updated: number;
            /**
             * Prices Updated
             * @default 0
             */
            prices_updated: number;
            /**
             * Unchanged
             * @default 0
             */
            unchanged: number;
        };
        /** MinMobileVersionIn */
        MinMobileVersionIn: {
            /**
             * Min Mobile Version
             * @example 1.4.0
             */
            min_mobile_version: string;
        };
        /** NamedOut */
        NamedOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
        };
        /** OptionCreateIn */
        OptionCreateIn: {
            /**
             * Bearing Id
             * Format: uuid
             */
            bearing_id: string;
            /**
             * Brand Id
             * Format: uuid
             */
            brand_id: string;
            /** Supplier Id */
            supplier_id?: string | null;
            /**
             * Type
             * @example 2RS
             */
            type?: string | null;
            /** Supplier Part No */
            supplier_part_no?: string | null;
            /**
             * City
             * @example Lahore
             */
            city?: string | null;
            /**
             * Stock
             * @default 0
             */
            stock: number;
            /** Price */
            price?: (number | string) | null;
        };
        /** OptionListOut */
        OptionListOut: {
            /** Items */
            items: components["schemas"]["BearingOptionAdminOut"][];
            /** Total */
            total: number;
        };
        /**
         * OptionUpdateIn
         * @description Only the fields sent are changed. Stock has its own endpoint.
         */
        OptionUpdateIn: {
            /** Brand Id */
            brand_id?: string | null;
            /**
             * Supplier Id
             * @description null removes the supplier
             */
            supplier_id?: string | null;
            /** Type */
            type?: string | null;
            /** Supplier Part No */
            supplier_part_no?: string | null;
            /**
             * City
             * @description null or '' clears it
             */
            city?: string | null;
            /** Is Active */
            is_active?: boolean | null;
        };
        /** OverviewAdminOut */
        OverviewAdminOut: {
            /** New Requests */
            new_requests: number;
            /** Trial */
            trial: number;
            /** Trial Expired */
            trial_expired: number;
            /** Approved Customers */
            approved_customers: number;
            /** Active Bearings */
            active_bearings: number;
            /** Recent Quotes */
            recent_quotes: components["schemas"]["QuoteAdminOut"][];
            /** Awaiting Approval */
            awaiting_approval: components["schemas"]["CustomerAdminOut"][];
        };
        /** PhoneIn */
        PhoneIn: {
            /**
             * Phone
             * @example +923001234567
             */
            phone: string;
        };
        /** PhoneOut */
        PhoneOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Phone E164 */
            phone_e164: string;
            /** Is Active */
            is_active: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** QuoteAdminOut */
        QuoteAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Reference */
            reference: string;
            /** Status */
            status: string;
            /**
             * Customer Id
             * Format: uuid
             */
            customer_id: string;
            /** Customer Company */
            customer_company: string | null;
            /** Customer Email */
            customer_email: string;
            /**
             * Option Id
             * Format: uuid
             */
            option_id: string;
            /** Supplier Id */
            supplier_id: string | null;
            /** Bearing Number */
            bearing_number: string;
            /** Brand */
            brand: string;
            /** Supplier */
            supplier: string | null;
            /** Type */
            type: string | null;
            /** Quantity */
            quantity: number;
            /** Is Backorder */
            is_backorder: boolean;
            /** Reply Via */
            reply_via: string;
            /** Reply To */
            reply_to: string;
            /** Customer Note */
            customer_note: string | null;
            /** Channel */
            channel: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Quoted At */
            quoted_at: string | null;
            /** Closed At */
            closed_at: string | null;
        };
        /** QuoteCreateIn */
        QuoteCreateIn: {
            /**
             * Option Id
             * Format: uuid
             */
            option_id: string;
            /** Quantity */
            quantity: number;
            reply_via: components["schemas"]["ReplyVia"];
            /**
             * Order Consent
             * @default false
             */
            order_consent: boolean;
            /** Note */
            note?: string | null;
        };
        /**
         * QuoteCustomerOut
         * @description The values are the snapshot taken when the request was made (DATABASE.md §1).
         */
        QuoteCustomerOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Reference */
            reference: string;
            status: components["schemas"]["QuoteStatus"];
            /** Bearing Number */
            bearing_number: string;
            /** Brand */
            brand: string;
            /** Type */
            type: string | null;
            /** Quantity */
            quantity: number;
            /** Is Backorder */
            is_backorder: boolean;
            reply_via: components["schemas"]["ReplyVia"];
            /** Reply To */
            reply_to: string;
            /** Note */
            note: string | null;
            /** Channel */
            channel: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** QuoteDetailAdminOut */
        QuoteDetailAdminOut: {
            quote: components["schemas"]["QuoteAdminOut"];
            /** History */
            history: components["schemas"]["QuoteStatusHistoryAdminOut"][];
            /** Emails */
            emails: components["schemas"]["QuoteEmailAdminOut"][];
        };
        /**
         * QuoteEmailAdminOut
         * @description Delivery status of one quote email (FR-ADM-7 view).
         */
        QuoteEmailAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Kind */
            kind: string;
            /** Status */
            status: string;
            /** To */
            to: string[];
            /** Cc */
            cc: string[];
            /** Subject */
            subject: string;
            /** Attempts */
            attempts: number;
            /** Last Error */
            last_error: string | null;
            /**
             * Next Attempt At
             * Format: date-time
             */
            next_attempt_at: string;
            /** Sent At */
            sent_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** QuoteListAdminOut */
        QuoteListAdminOut: {
            /** Items */
            items: components["schemas"]["QuoteAdminOut"][];
            /** Total */
            total: number;
        };
        /** QuoteListCustomerOut */
        QuoteListCustomerOut: {
            /** Items */
            items: components["schemas"]["QuoteCustomerOut"][];
            /** Total */
            total: number;
        };
        /** @enum {string} */
        QuoteStatus: "requested" | "quoted" | "closed" | "cancelled";
        /** QuoteStatusHistoryAdminOut */
        QuoteStatusHistoryAdminOut: {
            /** From Status */
            from_status: string | null;
            /** To Status */
            to_status: string;
            /** Changed By Admin Id */
            changed_by_admin_id: string | null;
            /** Note */
            note: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** QuoteStatusIn */
        QuoteStatusIn: {
            status: components["schemas"]["QuoteStatus"];
            /** Note */
            note?: string | null;
        };
        /** RefreshIn */
        RefreshIn: {
            /** Refresh Token */
            refresh_token: string;
        };
        /** @enum {string} */
        ReplyVia: "email" | "whatsapp";
        /** ResendCodeIn */
        ResendCodeIn: {
            /** Email */
            email: string;
        };
        /**
         * SearchFiltersCustomerOut
         * @description The choices for the brand and city filters, for this search.
         */
        SearchFiltersCustomerOut: {
            /** Brands */
            brands: components["schemas"]["BrandCustomerOut"][];
            /** Cities */
            cities: string[];
        };
        /** SetPasswordIn */
        SetPasswordIn: {
            /** Email */
            email: string;
            /**
             * Setup Code
             * @example K7QM-3XPA-W9TD
             */
            setup_code: string;
            /** New Password */
            new_password: string;
        };
        /**
         * SetupCodeOut
         * @description Give this code to the customer. It is shown only once and works only once.
         */
        SetupCodeOut: {
            /** Setup Code */
            setup_code: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /**
         * SignupAcceptedOut
         * @description Always the same answer, so the endpoint does not reveal which emails have accounts.
         */
        SignupAcceptedOut: {
            /**
             * Message
             * @default If this email can be registered, a verification code has been sent to it.
             */
            message: string;
            /** Code Expires In Seconds */
            code_expires_in_seconds: number;
        };
        /** SignupIn */
        SignupIn: {
            /**
             * Email
             * Format: email
             * @example buyer@company.com
             */
            email: string;
            /**
             * Phone
             * @example +923001234567
             */
            phone: string;
            /** Password */
            password: string;
        };
        /**
         * StockIn
         * @description Only the fields sent are changed; price null clears it.
         */
        StockIn: {
            /** Stock */
            stock?: number | null;
            /** Price */
            price?: (number | string) | null;
        };
        /** SupplierAdminOut */
        SupplierAdminOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Notes */
            notes: string | null;
            /** Is Active */
            is_active: boolean;
            /** Emails */
            emails: components["schemas"]["SupplierEmailOut"][];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** SupplierCreateIn */
        SupplierCreateIn: {
            /**
             * Name
             * @example Karachi Bearing House
             */
            name: string;
            /** Notes */
            notes?: string | null;
            /** Emails */
            emails?: components["schemas"]["SupplierEmailIn"][];
        };
        /** SupplierEmailIn */
        SupplierEmailIn: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /**
             * Kind
             * @default to
             * @enum {string}
             */
            kind: "to" | "cc";
        };
        /** SupplierEmailOut */
        SupplierEmailOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /** Kind */
            kind: string;
            /** Is Active */
            is_active: boolean;
        };
        /** SupplierEmailUpdateIn */
        SupplierEmailUpdateIn: {
            /** Kind */
            kind?: ("to" | "cc") | null;
            /** Is Active */
            is_active?: boolean | null;
        };
        /** SupplierListOut */
        SupplierListOut: {
            /** Items */
            items: components["schemas"]["SupplierAdminOut"][];
            /** Total */
            total: number;
        };
        /**
         * SupplierUpdateIn
         * @description Only the fields sent are changed.
         */
        SupplierUpdateIn: {
            /** Name */
            name?: string | null;
            /** Notes */
            notes?: string | null;
            /** Is Active */
            is_active?: boolean | null;
        };
        /** TokenPairOut */
        TokenPairOut: {
            /** Access Token */
            access_token: string;
            /** Refresh Token */
            refresh_token: string;
            /**
             * Token Type
             * @default bearer
             * @constant
             */
            token_type: "bearer";
            /**
             * Access Expires At
             * Format: date-time
             */
            access_expires_at: string;
            /**
             * Refresh Expires At
             * Format: date-time
             */
            refresh_expires_at: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** VerifyEmailIn */
        VerifyEmailIn: {
            /** Email */
            email: string;
            /**
             * Code
             * @example 482913
             */
            code: string;
            /** Password */
            password: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    login_api_v1_admin_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AdminLoginIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenPairOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    refresh_api_v1_admin_auth_refresh_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RefreshIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenPairOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_api_v1_admin_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    me_api_v1_admin_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminMeOut"];
                };
            };
        };
    };
    list_customers_api_v1_admin_customers_get: {
        parameters: {
            query?: {
                /** @description Email, company, contact name or phone */
                q?: string | null;
                /** @description trial_expired = signed up, trial over, waiting for approval (blocked) */
                status?: components["schemas"]["AccessStatus"] | null;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_customer_api_v1_admin_customers_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CustomerCreateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerCreatedOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_customer_api_v1_admin_customers__customer_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_customer_api_v1_admin_customers__customer_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CustomerUpdateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_customer_api_v1_admin_customers__customer_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deactivate_customer_api_v1_admin_customers__customer_id__deactivate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    activate_customer_api_v1_admin_customers__customer_id__activate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomerAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_credential_api_v1_admin_customers__customer_id__reset_credential_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SetupCodeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_sessions_api_v1_admin_customers__customer_id__revoke_sessions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_phones_api_v1_admin_customers__customer_id__phones_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PhoneOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_phone_api_v1_admin_customers__customer_id__phones_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PhoneIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PhoneOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deactivate_phone_api_v1_admin_customers__customer_id__phones__phone_id__deactivate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                customer_id: string;
                phone_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PhoneOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_app_config_api_v1_admin_app_config_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigOut"];
                };
            };
        };
    };
    set_app_config_api_v1_admin_app_config_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MinMobileVersionIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_brands_api_v1_admin_brands_get: {
        parameters: {
            query?: {
                q?: string | null;
                is_active?: boolean | null;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BrandListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_brand_api_v1_admin_brands_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BrandCreateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BrandAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_brand_api_v1_admin_brands__brand_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                brand_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BrandAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_brand_api_v1_admin_brands__brand_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                brand_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BrandUpdateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BrandAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_bearings_api_v1_admin_bearings_get: {
        parameters: {
            query?: {
                /** @description Bearing number, brand or supplier name */
                q?: string | null;
                brand_id?: string | null;
                supplier_id?: string | null;
                is_active?: boolean | null;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_bearing_api_v1_admin_bearings_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BearingCreateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_bearing_api_v1_admin_bearings__bearing_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                bearing_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingDetailAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_bearing_api_v1_admin_bearings__bearing_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                bearing_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BearingUpdateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_options_api_v1_admin_options_get: {
        parameters: {
            query?: {
                bearing_id?: string | null;
                brand_id?: string | null;
                supplier_id?: string | null;
                is_active?: boolean | null;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptionListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_option_api_v1_admin_options_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OptionCreateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingOptionAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_catalog_entry_api_v1_admin_catalog_entries_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CatalogEntryIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogEntryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_option_api_v1_admin_options__option_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                option_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingOptionAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_option_api_v1_admin_options__option_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                option_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OptionUpdateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingOptionAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_stock_api_v1_admin_options__option_id__stock_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                option_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StockIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BearingOptionAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_suppliers_api_v1_admin_suppliers_get: {
        parameters: {
            query?: {
                q?: string | null;
                is_active?: boolean | null;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SupplierListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_supplier_api_v1_admin_suppliers_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SupplierCreateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SupplierAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_supplier_api_v1_admin_suppliers__supplier_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                supplier_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SupplierAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_supplier_api_v1_admin_suppliers__supplier_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                supplier_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SupplierUpdateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SupplierAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_supplier_email_api_v1_admin_suppliers__supplier_id__emails_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                supplier_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SupplierEmailIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SupplierEmailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_supplier_email_api_v1_admin_suppliers__supplier_id__emails__email_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                supplier_id: string;
                email_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SupplierEmailUpdateIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SupplierEmailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_imports_api_v1_admin_imports_get: {
        parameters: {
            query?: {
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upload_import_api_v1_admin_imports_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_import_api_v1_admin_imports_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogImportDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_import_api_v1_admin_imports__import_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                import_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogImportDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_import_api_v1_admin_imports__import_id__apply_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                import_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogImportDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revert_import_api_v1_admin_imports__import_id__revert_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                import_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogImportDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_quotes_api_v1_admin_quotes_get: {
        parameters: {
            query?: {
                status?: components["schemas"]["QuoteStatus"] | null;
                customer_id?: string | null;
                supplier_id?: string | null;
                /** @description Where the request came from */
                channel?: ("app" | "whatsapp") | null;
                /** @description How the customer wants our reply */
                reply_via?: ("email" | "whatsapp") | null;
                /** @description true: order requests (not in stock); false: quote requests */
                is_backorder?: boolean | null;
                /** @description Inclusive, ISO 8601 */
                created_from?: string | null;
                /** @description Exclusive, ISO 8601 */
                created_to?: string | null;
                /** @description Reference, bearing number, company or email */
                q?: string | null;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuoteListAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_quote_api_v1_admin_quotes__quote_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quote_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuoteDetailAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_status_api_v1_admin_quotes__quote_id__status_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quote_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["QuoteStatusIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuoteDetailAdminOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    quote_emails_api_v1_admin_quotes__quote_id__emails_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quote_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuoteEmailAdminOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_overview_api_v1_admin_overview_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OverviewAdminOut"];
                };
            };
        };
    };
}
