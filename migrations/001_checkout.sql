begin;
create or replace function public.qb_checkout(buyer uuid, recipient text, phone text, address text, payment text, fee integer)
returns jsonb language plpgsql security invoker set search_path = public, pg_temp as $$
declare
    cart_line record;
    product public.products%rowtype;
    invoice public.orders%rowtype;
    lines jsonb := '[]'::jsonb;
    subtotal_value integer := 0;
    order_number text := 'QB-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8));
begin
    for cart_line in select sku, qty from public.cart_items where user_id = buyer order by sku for update loop
        update public.products set stock = stock - cart_line.qty
          where sku = cart_line.sku and cart_line.qty > 0 and stock >= cart_line.qty returning * into product;
        if not found then raise exception 'Requested stock unavailable'; end if;
        subtotal_value := subtotal_value + product.price * cart_line.qty;
        lines := lines || jsonb_build_object('sku', product.sku, 'name', product.name, 'unit_price', product.price,
                                              'qty', cart_line.qty, 'order_id', order_number);
        delete from public.cart_items where user_id = buyer and sku = cart_line.sku;
    end loop;
    if lines = '[]'::jsonb then raise exception 'Your cart is empty'; end if;
    insert into public.orders (id,user_id,status,subtotal,delivery_fee,total,ship_name,ship_phone,ship_address,payment_method,created_at)
        values (order_number,buyer,'placed',subtotal_value,fee,subtotal_value+fee,recipient,phone,address,payment,now())
        returning * into invoice;
    insert into public.order_items (order_id,sku,name,unit_price,qty)
        select order_number,item.sku,item.name,item.unit_price,item.qty
        from jsonb_to_recordset(lines) as item(sku text,name text,unit_price integer,qty integer);
    return to_jsonb(invoice) || jsonb_build_object('items',lines);
end;
$$;
revoke all on function public.qb_checkout(uuid,text,text,text,text,integer) from public, anon, authenticated;
grant execute on function public.qb_checkout(uuid,text,text,text,text,integer) to service_role;
commit;
