<?php
// Run inside a fresh WordPress test installation via wp eval-file.
if (!defined('ABSPATH') || !class_exists('WC_Product_Simple')) throw new RuntimeException('Activate WooCommerce first.');
function field_page($slug,$title,$content,$type='page'){
    $old=get_page_by_path($slug,OBJECT,$type);
    if($old) return $old->ID;
    return wp_insert_post(array('post_title'=>$title,'post_name'=>$slug,'post_content'=>$content,'post_type'=>$type,'post_status'=>'publish'),true);
}
$home=field_page('home','Take the long way.','<!-- wp:heading --><h2 class="wp-block-heading">A field guide to the Front Range</h2><!-- /wp:heading --><!-- wp:paragraph --><p>Walk with a local guide, build a dependable kit and find a quieter corner of northern Colorado.</p><!-- /wp:paragraph --><!-- wp:shortcode -->[alpine_trips]<!-- /wp:shortcode -->');
update_option('show_on_front','page');update_option('page_on_front',$home);
update_option('page_for_posts',field_page('journal','Adventure journal',''));
field_page('about','Rooted in Fort Collins','<!-- wp:paragraph --><p>Alpine Commerce is a fictional Colorado outfitter built around a simple field habit. Carry what earns its place, leave room for a detour and share what you learn on the way home.</p><!-- /wp:paragraph -->');
field_page('contact','Ask the field desk','<!-- wp:shortcode -->[alpine_contact]<!-- /wp:shortcode -->');
field_page('meadow-loop','Foothills meadow loop','Meet at the fictional Cedar Gate trailhead for a guided three-mile morning walk. Bring water, a wind layer and sturdy shoes.','alpine_trip');
field_page('dawn-kit','What goes in a dawn pack','<!-- wp:paragraph --><p>Pack the night before. Put a warm layer near the top, keep the water bottle upright and leave a side pocket free for a folded map. At the trailhead, take one minute to check the weather and decide on a turnaround time.</p><!-- /wp:paragraph -->','post');
field_page('after-the-rain','Field notes after the rain','<!-- wp:paragraph --><p>When the foothill trails soften, we choose the gravel approach. A shorter route can still leave a full morning for sketching contours and watching the clouds lift.</p><!-- /wp:paragraph -->','post');
foreach(array(array('AC-WALK','Meadow loop · sample Saturday departure',48,8),array('AC-STUDIO','Map-reading field session · sample Sunday departure',65,6),array('AC-CLUB','Field club · one-year demo pass',95,20)) as $row){
    if(wc_get_product_id_by_sku($row[0])) continue;
    $product=new WC_Product_Simple();$product->set_name($row[1]);$product->set_sku($row[0]);$product->set_regular_price((string)$row[2]);$product->set_virtual(true);$product->set_manage_stock(true);$product->set_stock_quantity($row[3]);$product->set_status('publish');
    $product->set_description($row[0]==='AC-CLUB'?'One year of sample field-club access. Single purchase with no automatic renewal.':'One seat on a fictional fixed departure. Quantities reserve seats through WooCommerce stock handling.');$product->save();
}
field_page('membership','The field club','<!-- wp:paragraph --><p>An annual pass for journal meetups and equipment clinics. This demo uses a single purchase.</p><!-- /wp:paragraph --><!-- wp:shortcode -->[products skus="AC-CLUB"]<!-- /wp:shortcode -->');
field_page('adventures','Join a field day','<!-- wp:paragraph --><p>Choose a sample departure, select your seats and use the offline test payment at checkout.</p><!-- /wp:paragraph --><!-- wp:shortcode -->[products skus="AC-WALK,AC-STUDIO"]<!-- /wp:shortcode -->');
WC_Install::create_pages();
update_option('woocommerce_bacs_settings',array('enabled'=>'yes','title'=>'Offline test order','description'=>'Demo only. Use fictional details. No money is collected.','instructions'=>'Sample reservation received. No payment is due.'));
update_option('woocommerce_enable_guest_checkout','yes');
update_option('blog_public','0');
flush_rewrite_rules();
