
export type Json = string | number | boolean | null | { [key: string]: Json | undefined } | Json[]

export type Database = {
  
  "graphql_public": {
          Tables: {
            [_ in never]: never
          }
          Views: {
            [_ in never]: never
          }
          Functions: {
            "graphql":
{ Args: { "extensions"?: Json,"operationName"?: string,"query"?: string,"variables"?: Json }; Returns: Json
                           }
          }
          Enums: {
            [_ in never]: never
          }
          CompositeTypes: {
            [_ in never]: never
          }
        },"public": {
          Tables: {
            "addresses": {
                  Row: {
                    "city": string,"created_at": string,"full_name": string,"id": string,"is_default": boolean,"phone": string,"postal_code": string,"region": string,"street": string,"user_id": string
                  }
                  ComputedFields: never
                  Insert: {
                    "city": string,"created_at"?: string,"full_name": string,"id"?: string,"is_default"?: boolean,"phone": string,"postal_code"?: string,"region": string,"street": string,"user_id"?: string
                  }
                  Update: {
                    "city"?: string,"created_at"?: string,"full_name"?: string,"id"?: string,"is_default"?: boolean,"phone"?: string,"postal_code"?: string,"region"?: string,"street"?: string,"user_id"?: string
                  }
                  Relationships: [
                    
                  ]
                },"brands": {
                  Row: {
                    "id": string,"name": string,"slug": string,"sort": number
                  }
                  ComputedFields: never
                  Insert: {
                    "id"?: string,"name": string,"slug": string,"sort"?: number
                  }
                  Update: {
                    "id"?: string,"name"?: string,"slug"?: string,"sort"?: number
                  }
                  Relationships: [
                    
                  ]
                },"categories": {
                  Row: {
                    "description": Json | null,"id": string,"image_url": string | null,"is_active": boolean,"kind": Database["public"]['Enums']["product_kind"],"name": NonNullable<Json>,"slug": string,"sort": number
                  }
                  ComputedFields: never
                  Insert: {
                    "description"?: Json | null,"id"?: string,"image_url"?: string | null,"is_active"?: boolean,"kind": Database["public"]['Enums']["product_kind"],"name": NonNullable<Json>,"slug": string,"sort"?: number
                  }
                  Update: {
                    "description"?: Json | null,"id"?: string,"image_url"?: string | null,"is_active"?: boolean,"kind"?: Database["public"]['Enums']["product_kind"],"name"?: NonNullable<Json>,"slug"?: string,"sort"?: number
                  }
                  Relationships: [
                    
                  ]
                },"compatibility": {
                  Row: {
                    "accessory_id": string,"id": string,"vehicle_id": string | null,"vehicle_kind": Database["public"]['Enums']["product_kind"] | null
                  }
                  ComputedFields: never
                  Insert: {
                    "accessory_id": string,"id"?: string,"vehicle_id"?: string | null,"vehicle_kind"?: Database["public"]['Enums']["product_kind"] | null
                  }
                  Update: {
                    "accessory_id"?: string,"id"?: string,"vehicle_id"?: string | null,"vehicle_kind"?: Database["public"]['Enums']["product_kind"] | null
                  }
                  Relationships: [
                    {
      foreignKeyName: "compatibility_accessory_id_fkey"
      columns: ["accessory_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    },{
      foreignKeyName: "compatibility_vehicle_id_fkey"
      columns: ["vehicle_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    }
                  ]
                },"contact_messages": {
                  Row: {
                    "created_at": string,"email": string,"id": string,"is_handled": boolean,"message": string,"name": string,"phone": string
                  }
                  ComputedFields: never
                  Insert: {
                    "created_at"?: string,"email": string,"id"?: string,"is_handled"?: boolean,"message": string,"name": string,"phone"?: string
                  }
                  Update: {
                    "created_at"?: string,"email"?: string,"id"?: string,"is_handled"?: boolean,"message"?: string,"name"?: string,"phone"?: string
                  }
                  Relationships: [
                    
                  ]
                },"content_pages": {
                  Row: {
                    "body": NonNullable<Json>,"slug": string,"title": NonNullable<Json>,"updated_at": string
                  }
                  ComputedFields: never
                  Insert: {
                    "body": NonNullable<Json>,"slug": string,"title": NonNullable<Json>,"updated_at"?: string
                  }
                  Update: {
                    "body"?: NonNullable<Json>,"slug"?: string,"title"?: NonNullable<Json>,"updated_at"?: string
                  }
                  Relationships: [
                    
                  ]
                },"discounts": {
                  Row: {
                    "category_id": string | null,"code": string,"created_at": string,"description": string,"ends_at": string | null,"id": string,"is_active": boolean,"min_subtotal": number,"per_customer_limit": number | null,"starts_at": string | null,"times_used": number,"type": Database["public"]['Enums']["discount_type"],"usage_limit": number | null,"value": number
                  }
                  ComputedFields: never
                  Insert: {
                    "category_id"?: string | null,"code": string,"created_at"?: string,"description"?: string,"ends_at"?: string | null,"id"?: string,"is_active"?: boolean,"min_subtotal"?: number,"per_customer_limit"?: number | null,"starts_at"?: string | null,"times_used"?: number,"type": Database["public"]['Enums']["discount_type"],"usage_limit"?: number | null,"value"?: number
                  }
                  Update: {
                    "category_id"?: string | null,"code"?: string,"created_at"?: string,"description"?: string,"ends_at"?: string | null,"id"?: string,"is_active"?: boolean,"min_subtotal"?: number,"per_customer_limit"?: number | null,"starts_at"?: string | null,"times_used"?: number,"type"?: Database["public"]['Enums']["discount_type"],"usage_limit"?: number | null,"value"?: number
                  }
                  Relationships: [
                    {
      foreignKeyName: "discounts_category_id_fkey"
      columns: ["category_id"]
isOneToOne: false
      referencedRelation: "categories"
      referencedColumns: ["id"]
    }
                  ]
                },"faq_items": {
                  Row: {
                    "answer": NonNullable<Json>,"id": string,"is_active": boolean,"question": NonNullable<Json>,"sort": number
                  }
                  ComputedFields: never
                  Insert: {
                    "answer": NonNullable<Json>,"id"?: string,"is_active"?: boolean,"question": NonNullable<Json>,"sort"?: number
                  }
                  Update: {
                    "answer"?: NonNullable<Json>,"id"?: string,"is_active"?: boolean,"question"?: NonNullable<Json>,"sort"?: number
                  }
                  Relationships: [
                    
                  ]
                },"inventory_movements": {
                  Row: {
                    "actor_id": string | null,"created_at": string,"delta": number,"id": number,"order_id": string | null,"reason": string,"stock_after": number,"variant_id": string
                  }
                  ComputedFields: never
                  Insert: {
                    "actor_id"?: string | null,"created_at"?: string,"delta": number,"id"?: never,"order_id"?: string | null,"reason": string,"stock_after": number,"variant_id": string
                  }
                  Update: {
                    "actor_id"?: string | null,"created_at"?: string,"delta"?: number,"id"?: never,"order_id"?: string | null,"reason"?: string,"stock_after"?: number,"variant_id"?: string
                  }
                  Relationships: [
                    {
      foreignKeyName: "inventory_movements_order_id_fkey"
      columns: ["order_id"]
isOneToOne: false
      referencedRelation: "orders"
      referencedColumns: ["id"]
    },{
      foreignKeyName: "inventory_movements_variant_id_fkey"
      columns: ["variant_id"]
isOneToOne: false
      referencedRelation: "product_variants"
      referencedColumns: ["id"]
    }
                  ]
                },"order_events": {
                  Row: {
                    "actor_id": string | null,"created_at": string,"id": number,"is_public": boolean,"note": string,"order_id": string,"status": Database["public"]['Enums']["order_status"] | null
                  }
                  ComputedFields: never
                  Insert: {
                    "actor_id"?: string | null,"created_at"?: string,"id"?: never,"is_public"?: boolean,"note"?: string,"order_id": string,"status"?: Database["public"]['Enums']["order_status"] | null
                  }
                  Update: {
                    "actor_id"?: string | null,"created_at"?: string,"id"?: never,"is_public"?: boolean,"note"?: string,"order_id"?: string,"status"?: Database["public"]['Enums']["order_status"] | null
                  }
                  Relationships: [
                    {
      foreignKeyName: "order_events_order_id_fkey"
      columns: ["order_id"]
isOneToOne: false
      referencedRelation: "orders"
      referencedColumns: ["id"]
    }
                  ]
                },"order_items": {
                  Row: {
                    "id": string,"image_url": string | null,"is_demo": boolean,"line_total": number,"name": NonNullable<Json>,"order_id": string,"product_id": string | null,"quantity": number,"sku": string,"unit_price": number,"variant_id": string | null,"variant_title": Json | null
                  }
                  ComputedFields: never
                  Insert: {
                    "id"?: string,"image_url"?: string | null,"is_demo"?: boolean,"line_total": number,"name": NonNullable<Json>,"order_id": string,"product_id"?: string | null,"quantity": number,"sku": string,"unit_price": number,"variant_id"?: string | null,"variant_title"?: Json | null
                  }
                  Update: {
                    "id"?: string,"image_url"?: string | null,"is_demo"?: boolean,"line_total"?: number,"name"?: NonNullable<Json>,"order_id"?: string,"product_id"?: string | null,"quantity"?: number,"sku"?: string,"unit_price"?: number,"variant_id"?: string | null,"variant_title"?: Json | null
                  }
                  Relationships: [
                    {
      foreignKeyName: "order_items_order_id_fkey"
      columns: ["order_id"]
isOneToOne: false
      referencedRelation: "orders"
      referencedColumns: ["id"]
    },{
      foreignKeyName: "order_items_product_id_fkey"
      columns: ["product_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    },{
      foreignKeyName: "order_items_variant_id_fkey"
      columns: ["variant_id"]
isOneToOne: false
      referencedRelation: "product_variants"
      referencedColumns: ["id"]
    }
                  ]
                },"orders": {
                  Row: {
                    "access_token": string,"city": string | null,"created_at": string,"customer_note": string,"delivery_method": Database["public"]['Enums']["delivery_method"],"discount_code": string | null,"discount_total": number,"display_currency": string,"email": string,"eur_rate": number,"full_name": string,"id": string,"idempotency_key": string,"is_demo": boolean,"locale": string,"number": string,"payment_method": Database["public"]['Enums']["payment_method"],"payment_status": Database["public"]['Enums']["payment_status"],"phone": string,"postal_code": string | null,"region": string | null,"shipping_total": number,"status": Database["public"]['Enums']["order_status"],"stock_restored": boolean,"street": string | null,"subtotal": number,"total": number,"tracking_number": string | null,"updated_at": string,"user_id": string | null
                  }
                  ComputedFields: never
                  Insert: {
                    "access_token"?: string,"city"?: string | null,"created_at"?: string,"customer_note"?: string,"delivery_method": Database["public"]['Enums']["delivery_method"],"discount_code"?: string | null,"discount_total"?: number,"display_currency"?: string,"email": string,"eur_rate": number,"full_name": string,"id"?: string,"idempotency_key": string,"is_demo"?: boolean,"locale"?: string,"number"?: string,"payment_method": Database["public"]['Enums']["payment_method"],"payment_status"?: Database["public"]['Enums']["payment_status"],"phone": string,"postal_code"?: string | null,"region"?: string | null,"shipping_total"?: number,"status"?: Database["public"]['Enums']["order_status"],"stock_restored"?: boolean,"street"?: string | null,"subtotal": number,"total": number,"tracking_number"?: string | null,"updated_at"?: string,"user_id"?: string | null
                  }
                  Update: {
                    "access_token"?: string,"city"?: string | null,"created_at"?: string,"customer_note"?: string,"delivery_method"?: Database["public"]['Enums']["delivery_method"],"discount_code"?: string | null,"discount_total"?: number,"display_currency"?: string,"email"?: string,"eur_rate"?: number,"full_name"?: string,"id"?: string,"idempotency_key"?: string,"is_demo"?: boolean,"locale"?: string,"number"?: string,"payment_method"?: Database["public"]['Enums']["payment_method"],"payment_status"?: Database["public"]['Enums']["payment_status"],"phone"?: string,"postal_code"?: string | null,"region"?: string | null,"shipping_total"?: number,"status"?: Database["public"]['Enums']["order_status"],"stock_restored"?: boolean,"street"?: string | null,"subtotal"?: number,"total"?: number,"tracking_number"?: string | null,"updated_at"?: string,"user_id"?: string | null
                  }
                  Relationships: [
                    
                  ]
                },"payments": {
                  Row: {
                    "actor_id": string | null,"amount": number,"created_at": string,"currency": string,"id": string,"method": Database["public"]['Enums']["payment_method"],"note": string,"order_id": string,"provider_ref": string | null,"status": Database["public"]['Enums']["payment_status"],"updated_at": string
                  }
                  ComputedFields: never
                  Insert: {
                    "actor_id"?: string | null,"amount": number,"created_at"?: string,"currency"?: string,"id"?: string,"method": Database["public"]['Enums']["payment_method"],"note"?: string,"order_id": string,"provider_ref"?: string | null,"status": Database["public"]['Enums']["payment_status"],"updated_at"?: string
                  }
                  Update: {
                    "actor_id"?: string | null,"amount"?: number,"created_at"?: string,"currency"?: string,"id"?: string,"method"?: Database["public"]['Enums']["payment_method"],"note"?: string,"order_id"?: string,"provider_ref"?: string | null,"status"?: Database["public"]['Enums']["payment_status"],"updated_at"?: string
                  }
                  Relationships: [
                    {
      foreignKeyName: "payments_order_id_fkey"
      columns: ["order_id"]
isOneToOne: false
      referencedRelation: "orders"
      referencedColumns: ["id"]
    }
                  ]
                },"product_media": {
                  Row: {
                    "alt": Json | null,"fit": string,"id": string,"poster_url": string | null,"product_id": string,"sort": number,"source_url": string | null,"type": Database["public"]['Enums']["media_type"],"url": string
                  }
                  ComputedFields: never
                  Insert: {
                    "alt"?: Json | null,"fit"?: string,"id"?: string,"poster_url"?: string | null,"product_id": string,"sort"?: number,"source_url"?: string | null,"type"?: Database["public"]['Enums']["media_type"],"url": string
                  }
                  Update: {
                    "alt"?: Json | null,"fit"?: string,"id"?: string,"poster_url"?: string | null,"product_id"?: string,"sort"?: number,"source_url"?: string | null,"type"?: Database["public"]['Enums']["media_type"],"url"?: string
                  }
                  Relationships: [
                    {
      foreignKeyName: "product_media_product_id_fkey"
      columns: ["product_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    }
                  ]
                },"product_variants": {
                  Row: {
                    "id": string,"image_url": string | null,"is_active": boolean,"low_stock_threshold": number,"price": number | null,"product_id": string,"sku": string,"sort": number,"stock": number,"title": Json | null
                  }
                  ComputedFields: never
                  Insert: {
                    "id"?: string,"image_url"?: string | null,"is_active"?: boolean,"low_stock_threshold"?: number,"price"?: number | null,"product_id": string,"sku": string,"sort"?: number,"stock"?: number,"title"?: Json | null
                  }
                  Update: {
                    "id"?: string,"image_url"?: string | null,"is_active"?: boolean,"low_stock_threshold"?: number,"price"?: number | null,"product_id"?: string,"sku"?: string,"sort"?: number,"stock"?: number,"title"?: Json | null
                  }
                  Relationships: [
                    {
      foreignKeyName: "product_variants_product_id_fkey"
      columns: ["product_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    }
                  ]
                },"products": {
                  Row: {
                    "battery_ah": number | null,"battery_v": number | null,"battery_wh": number | null,"brakes": (Database["public"]['Enums']["brake_kind"])[],"brand_id": string | null,"category_id": string,"charge_time_h": number | null,"compare_at_price": number | null,"created_at": string,"description": Json | null,"extra_specs": NonNullable<Json>,"id": string,"is_demo": boolean,"is_featured": boolean,"is_foldable": boolean | null,"is_staff_pick": boolean,"max_load_kg": number | null,"motor_layout": Database["public"]['Enums']["motor_layout"] | null,"motor_power_w": number | null,"name": NonNullable<Json>,"peak_power_w": number | null,"price": number,"range_km": number | null,"rating_avg": number | null,"rating_count": number,"removable_battery": boolean | null,"shipping_weight_kg": number | null,"slug": string,"spec_source_url": string | null,"status": Database["public"]['Enums']["product_status"],"summary": Json | null,"suspension": Database["public"]['Enums']["suspension_kind"] | null,"tire_size_in": number | null,"top_speed_kmh": number | null,"updated_at": string,"warranty_months": number | null,"water_rating": string | null,"weight_kg": number | null
                  }
                  ComputedFields: never
                  Insert: {
                    "battery_ah"?: number | null,"battery_v"?: number | null,"battery_wh"?: number | null,"brakes"?: (Database["public"]['Enums']["brake_kind"])[],"brand_id"?: string | null,"category_id": string,"charge_time_h"?: number | null,"compare_at_price"?: number | null,"created_at"?: string,"description"?: Json | null,"extra_specs"?: NonNullable<Json>,"id"?: string,"is_demo"?: boolean,"is_featured"?: boolean,"is_foldable"?: boolean | null,"is_staff_pick"?: boolean,"max_load_kg"?: number | null,"motor_layout"?: Database["public"]['Enums']["motor_layout"] | null,"motor_power_w"?: number | null,"name": NonNullable<Json>,"peak_power_w"?: number | null,"price": number,"range_km"?: number | null,"rating_avg"?: number | null,"rating_count"?: number,"removable_battery"?: boolean | null,"shipping_weight_kg"?: number | null,"slug": string,"spec_source_url"?: string | null,"status"?: Database["public"]['Enums']["product_status"],"summary"?: Json | null,"suspension"?: Database["public"]['Enums']["suspension_kind"] | null,"tire_size_in"?: number | null,"top_speed_kmh"?: number | null,"updated_at"?: string,"warranty_months"?: number | null,"water_rating"?: string | null,"weight_kg"?: number | null
                  }
                  Update: {
                    "battery_ah"?: number | null,"battery_v"?: number | null,"battery_wh"?: number | null,"brakes"?: (Database["public"]['Enums']["brake_kind"])[],"brand_id"?: string | null,"category_id"?: string,"charge_time_h"?: number | null,"compare_at_price"?: number | null,"created_at"?: string,"description"?: Json | null,"extra_specs"?: NonNullable<Json>,"id"?: string,"is_demo"?: boolean,"is_featured"?: boolean,"is_foldable"?: boolean | null,"is_staff_pick"?: boolean,"max_load_kg"?: number | null,"motor_layout"?: Database["public"]['Enums']["motor_layout"] | null,"motor_power_w"?: number | null,"name"?: NonNullable<Json>,"peak_power_w"?: number | null,"price"?: number,"range_km"?: number | null,"rating_avg"?: number | null,"rating_count"?: number,"removable_battery"?: boolean | null,"shipping_weight_kg"?: number | null,"slug"?: string,"spec_source_url"?: string | null,"status"?: Database["public"]['Enums']["product_status"],"summary"?: Json | null,"suspension"?: Database["public"]['Enums']["suspension_kind"] | null,"tire_size_in"?: number | null,"top_speed_kmh"?: number | null,"updated_at"?: string,"warranty_months"?: number | null,"water_rating"?: string | null,"weight_kg"?: number | null
                  }
                  Relationships: [
                    {
      foreignKeyName: "products_brand_id_fkey"
      columns: ["brand_id"]
isOneToOne: false
      referencedRelation: "brands"
      referencedColumns: ["id"]
    },{
      foreignKeyName: "products_category_id_fkey"
      columns: ["category_id"]
isOneToOne: false
      referencedRelation: "categories"
      referencedColumns: ["id"]
    }
                  ]
                },"profiles": {
                  Row: {
                    "created_at": string,"email": string,"full_name": string,"id": string,"locale": string,"phone": string,"role": Database["public"]['Enums']["app_role"]
                  }
                  ComputedFields: never
                  Insert: {
                    "created_at"?: string,"email": string,"full_name"?: string,"id": string,"locale"?: string,"phone"?: string,"role"?: Database["public"]['Enums']["app_role"]
                  }
                  Update: {
                    "created_at"?: string,"email"?: string,"full_name"?: string,"id"?: string,"locale"?: string,"phone"?: string,"role"?: Database["public"]['Enums']["app_role"]
                  }
                  Relationships: [
                    
                  ]
                },"rate_limits": {
                  Row: {
                    "hits": number,"key": string,"window_start": string
                  }
                  ComputedFields: never
                  Insert: {
                    "hits"?: number,"key": string,"window_start": string
                  }
                  Update: {
                    "hits"?: number,"key"?: string,"window_start"?: string
                  }
                  Relationships: [
                    
                  ]
                },"reviews": {
                  Row: {
                    "admin_reply": string,"author_name": string,"body": string,"created_at": string,"id": string,"product_id": string,"rating": number,"status": Database["public"]['Enums']["review_status"],"title": string,"user_id": string
                  }
                  ComputedFields: never
                  Insert: {
                    "admin_reply"?: string,"author_name"?: string,"body": string,"created_at"?: string,"id"?: string,"product_id": string,"rating": number,"status"?: Database["public"]['Enums']["review_status"],"title"?: string,"user_id"?: string
                  }
                  Update: {
                    "admin_reply"?: string,"author_name"?: string,"body"?: string,"created_at"?: string,"id"?: string,"product_id"?: string,"rating"?: number,"status"?: Database["public"]['Enums']["review_status"],"title"?: string,"user_id"?: string
                  }
                  Relationships: [
                    {
      foreignKeyName: "reviews_product_id_fkey"
      columns: ["product_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    }
                  ]
                },"shipping_zones": {
                  Row: {
                    "base_price": number,"cod_allowed": boolean,"eta_max_days": number,"eta_min_days": number,"free_over": number | null,"id": string,"included_kg": number,"is_active": boolean,"name": NonNullable<Json>,"price_per_extra_kg": number,"regions": (string)[],"sort": number
                  }
                  ComputedFields: never
                  Insert: {
                    "base_price": number,"cod_allowed"?: boolean,"eta_max_days"?: number,"eta_min_days"?: number,"free_over"?: number | null,"id"?: string,"included_kg"?: number,"is_active"?: boolean,"name": NonNullable<Json>,"price_per_extra_kg"?: number,"regions"?: (string)[],"sort"?: number
                  }
                  Update: {
                    "base_price"?: number,"cod_allowed"?: boolean,"eta_max_days"?: number,"eta_min_days"?: number,"free_over"?: number | null,"id"?: string,"included_kg"?: number,"is_active"?: boolean,"name"?: NonNullable<Json>,"price_per_extra_kg"?: number,"regions"?: (string)[],"sort"?: number
                  }
                  Relationships: [
                    
                  ]
                },"store_settings": {
                  Row: {
                    "is_public": boolean,"key": string,"updated_at": string,"value": NonNullable<Json>
                  }
                  ComputedFields: never
                  Insert: {
                    "is_public"?: boolean,"key": string,"updated_at"?: string,"value": NonNullable<Json>
                  }
                  Update: {
                    "is_public"?: boolean,"key"?: string,"updated_at"?: string,"value"?: NonNullable<Json>
                  }
                  Relationships: [
                    
                  ]
                },"wishlist_items": {
                  Row: {
                    "created_at": string,"product_id": string,"user_id": string
                  }
                  ComputedFields: never
                  Insert: {
                    "created_at"?: string,"product_id": string,"user_id"?: string
                  }
                  Update: {
                    "created_at"?: string,"product_id"?: string,"user_id"?: string
                  }
                  Relationships: [
                    {
      foreignKeyName: "wishlist_items_product_id_fkey"
      columns: ["product_id"]
isOneToOne: false
      referencedRelation: "products"
      referencedColumns: ["id"]
    }
                  ]
                }
          }
          Views: {
            [_ in never]: never
          }
          Functions: {
            "adjust_stock":
{ Args: { "p_delta": number,"p_reason": string,"p_variant": string }; Returns: number
                           },
"apply_order_status":
{ Args: { "p_note": string,"p_order": string,"p_public": boolean,"p_status": Database["public"]['Enums']["order_status"],"p_tracking": string }; Returns: undefined
                           },
"best_sellers":
{ Args: { "p_limit"?: number }; Returns: {
              "product_id": string,"units": number
            }[]
                           },
"cancel_my_order":
{ Args: { "p_order": string }; Returns: undefined
                           },
"customer_list":
{ Args: { "p_limit"?: number,"p_search"?: string }; Returns: {
              "email": string,"full_name": string,"last_order": string,"orders": number,"phone": string,"role": Database["public"]['Enums']["app_role"],"spent": number,"user_id": string
            }[]
                           },
"has_received":
{ Args: { "p_product": string }; Returns: boolean
                           },
"hit_rate_limit":
{ Args: { "p_key": string,"p_max": number,"p_seconds": number }; Returns: boolean
                           },
"is_admin":
{ Args: Record<PropertyKey, never>; Returns: boolean
                           },
"is_staff":
{ Args: Record<PropertyKey, never>; Returns: boolean
                           },
"move_stock":
{ Args: { "p_delta": number,"p_order"?: string,"p_reason": string,"p_variant": string }; Returns: number
                           },
"place_order":
{ Args: { "p": Json }; Returns: Json
                           },
"quote_cart":
{ Args: { "p_code"?: string,"p_delivery"?: Database["public"]['Enums']["delivery_method"],"p_email"?: string,"p_items": Json,"p_region"?: string }; Returns: Json
                           },
"record_payment":
{ Args: { "p_amount": number,"p_method": Database["public"]['Enums']["payment_method"],"p_note"?: string,"p_order": string,"p_status": Database["public"]['Enums']["payment_status"] }; Returns: undefined
                           },
"remove_demo_data":
{ Args: Record<PropertyKey, never>; Returns: Json
                           },
"sales_overview":
{ Args: { "p_from": string,"p_include_demo"?: boolean,"p_to": string }; Returns: Json
                           },
"save_product":
{ Args: { "p": Json }; Returns: string
                           },
"set_order_status":
{ Args: { "p_note"?: string,"p_order": string,"p_public"?: boolean,"p_status": Database["public"]['Enums']["order_status"],"p_tracking"?: string }; Returns: undefined
                           },
"set_user_role":
{ Args: { "p_role": Database["public"]['Enums']["app_role"],"p_user": string }; Returns: undefined
                           },
"setting":
{ Args: { "p_field": string,"p_key": string }; Returns: Json
                           },
"settle_online_payment":
{ Args: { "p_amount": number,"p_currency": string,"p_provider_ref": string,"p_status": Database["public"]['Enums']["payment_status"] }; Returns: Json
                           }
          }
          Enums: {
            "app_role": "customer"|"staff"|"admin","brake_kind": "hydraulic_disc"|"mechanical_disc"|"drum"|"electronic"|"rim","delivery_method": "courier"|"pickup","discount_type": "percent"|"fixed"|"free_shipping","media_type": "image"|"video","motor_layout": "hub"|"dual_hub"|"mid","order_status": "pending"|"confirmed"|"processing"|"shipped"|"ready_for_pickup"|"delivered"|"cancelled"|"returned","payment_method": "cash_on_delivery"|"pay_at_pickup"|"bank_transfer"|"maib_card","payment_status": "unpaid"|"pending"|"paid"|"failed"|"refunded","product_kind": "scooter"|"ebike"|"dirtbike"|"accessory"|"part","product_status": "draft"|"active"|"archived","review_status": "pending"|"approved"|"rejected","suspension_kind": "none"|"front"|"rear"|"dual"
          }
          CompositeTypes: {
            [_ in never]: never
          }
        }
}

type DatabaseWithoutInternals = Omit<Database, '__InternalSupabase'>

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never = never
> = DefaultSchemaTableNameOrOptions extends { schema: keyof DatabaseWithoutInternals }
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
  ? (DefaultSchema["Tables"] & DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
      Row: infer R
    }
    ? R
    : never
  : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never
> = DefaultSchemaTableNameOrOptions extends { schema: keyof DatabaseWithoutInternals }
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
  ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
      Insert: infer I
    }
    ? I
    : never
  : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never
> = DefaultSchemaTableNameOrOptions extends { schema: keyof DatabaseWithoutInternals }
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
  ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
      Update: infer U
    }
    ? U
    : never
  : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never = never
> = DefaultSchemaEnumNameOrOptions extends { schema: keyof DatabaseWithoutInternals }
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
  ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
  : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never = never
> = PublicCompositeTypeNameOrOptions extends { schema: keyof DatabaseWithoutInternals }
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
  ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
  : never

export const Constants = {
  "graphql_public": {
          Enums: {
            
          }
        },"public": {
          Enums: {
            "app_role": ["customer", "staff", "admin"],"brake_kind": ["hydraulic_disc", "mechanical_disc", "drum", "electronic", "rim"],"delivery_method": ["courier", "pickup"],"discount_type": ["percent", "fixed", "free_shipping"],"media_type": ["image", "video"],"motor_layout": ["hub", "dual_hub", "mid"],"order_status": ["pending", "confirmed", "processing", "shipped", "ready_for_pickup", "delivered", "cancelled", "returned"],"payment_method": ["cash_on_delivery", "pay_at_pickup", "bank_transfer", "maib_card"],"payment_status": ["unpaid", "pending", "paid", "failed", "refunded"],"product_kind": ["scooter", "ebike", "dirtbike", "accessory", "part"],"product_status": ["draft", "active", "archived"],"review_status": ["pending", "approved", "rejected"],"suspension_kind": ["none", "front", "rear", "dual"]
          }
        }
} as const
