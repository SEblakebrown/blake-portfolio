<?php
/*
Plugin Name: Alpine Field Operations
Description: Adventure itineraries, editorial access and private synthetic contact requests.
Version: 1.0
*/
defined('ABSPATH') || exit;
add_action('init', function () {
    register_post_type('alpine_trip', array('label'=>'Itineraries','public'=>true,'show_in_rest'=>true,'supports'=>array('title','editor','thumbnail'),'rewrite'=>array('slug'=>'itinerary')));
    register_post_type('alpine_message', array('label'=>'Demo enquiries','public'=>false,'show_ui'=>true,'map_meta_cap'=>true,'capabilities'=>array('edit_posts'=>'manage_options','create_posts'=>'manage_options','edit_others_posts'=>'manage_options','read_private_posts'=>'manage_options','publish_posts'=>'manage_options','delete_posts'=>'manage_options')));
});
add_action('rest_api_init',function () {
    register_rest_route('alpine/v1','/itineraries',array('methods'=>'GET','permission_callback'=>'__return_true','callback'=>function () {
        return array_map(function($post){return array('title'=>get_the_title($post),'url'=>get_permalink($post));},get_posts(array('post_type'=>'alpine_trip','post_status'=>'publish','numberposts'=>20)));
    }));
});
add_shortcode('alpine_trips',function () {
    $html='<div class="grid">';
    foreach(get_posts(array('post_type'=>'alpine_trip','numberposts'=>8)) as $post)
        $html.='<a class="card" href="'.esc_url(get_permalink($post)).'"><h3>'.esc_html(get_the_title($post)).'</h3><p>'.esc_html(wp_trim_words(wp_strip_all_tags($post->post_content),22)).'</p></a>';
    return $html.'</div>';
});
add_shortcode('alpine_contact',function () {
    ob_start(); ?>
    <p>Use this synthetic enquiry to try the contact workflow. Choose a sample topic and party size.</p>
    <?php if(isset($_GET['field_status'])): ?><p role="status"><?php echo esc_html('received' === $_GET['field_status'] ? 'Your sample enquiry was recorded.' : 'Please check your selections or wait a minute before sending another enquiry.'); ?></p><?php endif; ?>
    <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
    <?php wp_nonce_field('alpine_enquiry'); ?><input type="hidden" name="action" value="alpine_enquiry">
    <label>Topic <select required name="topic"><option value="">Choose a topic</option><option>Membership</option><option>Trail day</option></select></label>
    <label>Party size <input required name="party" type="number" min="1" max="8"></label>
    <label class="trap" aria-hidden="true">Website <input name="website" tabindex="-1" autocomplete="off"></label>
    <button>Send sample enquiry</button></form><?php return ob_get_clean();
});
function alpine_enquiry() {
    check_admin_referer('alpine_enquiry');
    $topic=sanitize_text_field(wp_unslash($_POST['topic'] ?? ''));
    $size=filter_var($_POST['party'] ?? '', FILTER_VALIDATE_INT, array('options'=>array('min_range'=>1,'max_range'=>8)));
    $key='alpine_rate_'.hash_hmac('sha256',$_SERVER['REMOTE_ADDR'] ?? 'local',wp_salt());
    $status='invalid';
    if(empty($_POST['website']) && !get_transient($key) && $size && in_array($topic,array('Membership','Trail day'),true)) {
        $id=wp_insert_post(array('post_type'=>'alpine_message','post_status'=>'private','post_title'=>$topic.' · party of '.$size),true);
        if(!is_wp_error($id) && $id) {set_transient($key,1,60); $status='received';}
    }
    wp_safe_redirect(add_query_arg('field_status',$status,get_permalink(get_page_by_path('contact')))); exit;
}
add_action('admin_post_nopriv_alpine_enquiry','alpine_enquiry');
add_action('admin_post_alpine_enquiry','alpine_enquiry');
